/* Zero-dependency ISO C99 native kernel for high-speed Monte Carlo
 * enterprise carbon-emission & ETS compliance-cost uncertainty analysis.
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>

static inline uint64_t xorshift64(uint64_t *state) {
    uint64_t x = *state;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    *state = x;
    return x;
}

static inline double u01(uint64_t *state) {
    return (double)(xorshift64(state) >> 11) * (1.0 / 9007199254740992.0);
}

static inline double rand_normal(uint64_t *state, int *has_spare, double *spare) {
    if (*has_spare) {
        *has_spare = 0;
        return *spare;
    }
    double u1 = u01(state);
    if (u1 < 1e-12) u1 = 1e-12;
    double u2 = u01(state);
    double r = sqrt(-2.0 * log(u1));
    double theta = 6.28318530717958647692 * u2;
    *spare = r * sin(theta);
    *has_spare = 1;
    return r * cos(theta);
}

static int cmp_double(const void *a, const void *b) {
    double da = *(const double *)a;
    double db = *(const double *)b;
    return (da > db) - (da < db);
}

/*
 * Simulates n_sims realizations of:
 *   E = sum_i (AD_i * (1 + sigma_ad_i * Z_ad)) * (EF_i * (1 + sigma_ef_i * Z_ef))
 *   Cost_wan = max(0, E - free_quota_tco2) * max(10, price_mean + price_std * Z_p) / 10000
 *
 * out_stats[12]:
 *   0: em_mean, 1: em_std, 2: em_p05, 3: em_p50, 4: em_p95, 5: breach_prob
 *   6: cost_mean, 7: cost_std, 8: cost_p05, 9: cost_p50, 10: cost_p95, 11: cost_cvar95
 */
void carbon_mc_kernel(
    int n_items,
    const double *ad,
    const double *ef,
    const double *sigma_ad,
    const double *sigma_ef,
    double free_quota_tco2,
    double price_mean,
    double price_std,
    int n_sims,
    uint64_t seed,
    double *out_stats
) {
    double *ems = (double *)malloc((size_t)n_sims * sizeof(double));
    double *costs = (double *)malloc((size_t)n_sims * sizeof(double));
    if (!ems || !costs) {
        free(ems);
        free(costs);
        return;
    }

    uint64_t rng = seed ? seed : 20261225ULL;
    int has_spare = 0;
    double spare = 0.0;

    double sum_em = 0.0, sum_em2 = 0.0;
    double sum_cost = 0.0, sum_cost2 = 0.0;
    int breach_count = 0;

    for (int s = 0; s < n_sims; ++s) {
        double e_tot = 0.0;
        for (int i = 0; i < n_items; ++i) {
            double z1 = rand_normal(&rng, &has_spare, &spare);
            double z2 = rand_normal(&rng, &has_spare, &spare);
            double ad_s = ad[i] * (1.0 + sigma_ad[i] * z1);
            double ef_s = ef[i] * (1.0 + sigma_ef[i] * z2);
            if (ad_s < 0.0) ad_s = 0.0;
            if (ef_s < 0.0) ef_s = 0.0;
            e_tot += ad_s * ef_s;
        }
        if (e_tot > free_quota_tco2) breach_count++;

        double zp = rand_normal(&rng, &has_spare, &spare);
        double p = price_mean + price_std * zp;
        if (p < 10.0) p = 10.0;
        double gap = e_tot - free_quota_tco2;
        double c_wan = (gap > 0.0 ? gap : 0.0) * p / 10000.0;

        ems[s] = e_tot;
        costs[s] = c_wan;
        sum_em += e_tot;
        sum_em2 += e_tot * e_tot;
        sum_cost += c_wan;
        sum_cost2 += c_wan * c_wan;
    }

    double em_mean = sum_em / n_sims;
    double em_var = sum_em2 / n_sims - em_mean * em_mean;
    double cost_mean = sum_cost / n_sims;
    double cost_var = sum_cost2 / n_sims - cost_mean * cost_mean;

    qsort(ems, (size_t)n_sims, sizeof(double), cmp_double);
    qsort(costs, (size_t)n_sims, sizeof(double), cmp_double);

    int i05 = (int)(0.05 * (n_sims - 1));
    int i50 = (int)(0.50 * (n_sims - 1));
    int i95 = (int)(0.95 * (n_sims - 1));

    /* Upper-tail CVaR 95% for compliance cost */
    double tail_sum = 0.0;
    int tail_cnt = 0;
    for (int s = i95; s < n_sims; ++s) {
        tail_sum += costs[s];
        tail_cnt++;
    }

    out_stats[0] = em_mean;
    out_stats[1] = sqrt(em_var > 0.0 ? em_var : 0.0);
    out_stats[2] = ems[i05];
    out_stats[3] = ems[i50];
    out_stats[4] = ems[i95];
    out_stats[5] = (double)breach_count / (double)n_sims;

    out_stats[6] = cost_mean;
    out_stats[7] = sqrt(cost_var > 0.0 ? cost_var : 0.0);
    out_stats[8] = costs[i05];
    out_stats[9] = costs[i50];
    out_stats[10] = costs[i95];
    out_stats[11] = tail_cnt > 0 ? tail_sum / tail_cnt : costs[i95];

    free(ems);
    free(costs);
}

/* v3.0: O(N) histogram-accelerated Monte Carlo (eliminates O(N log N) qsort overhead) */
void carbon_mc_fast_kernel(
    int n_items,
    const double *ad,
    const double *ef,
    const double *sigma_ad,
    const double *sigma_ef,
    double free_quota_tco2,
    double price_mean,
    double price_std,
    int n_sims,
    uint64_t seed,
    double *out_stats
) {
    /* Fast base estimate for histogram bounds */
    double base_e = 0.0, var_e = 0.0;
    for (int i = 0; i < n_items; ++i) {
        double m = ad[i] * ef[i];
        base_e += m;
        double sv = sigma_ad[i] * sigma_ad[i] + sigma_ef[i] * sigma_ef[i];
        var_e += m * m * sv;
    }
    double est_std = sqrt(var_e > 1e-9 ? var_e : 1.0);
    double e_min = base_e - 6.0 * est_std;
    double e_max = base_e + 6.0 * est_std;
    double e_inv = 2048.0 / (e_max - e_min);

    double c_max = (base_e + 5.0 * est_std - free_quota_tco2) * (price_mean + 5.0 * price_std) / 10000.0;
    if (c_max < 10.0) c_max = 10.0;
    double c_inv = 2048.0 / c_max;

    int e_hist[2048] = {0};
    int c_hist[2048] = {0};

    uint64_t rng = seed ? seed : 20261225ULL;
    int has_spare = 0;
    double spare = 0.0;

    double sum_em = 0.0, sum_em2 = 0.0;
    double sum_cost = 0.0, sum_cost2 = 0.0;
    int breach_count = 0;

    for (int s = 0; s < n_sims; ++s) {
        double e_tot = 0.0;
        for (int i = 0; i < n_items; ++i) {
            double z1 = rand_normal(&rng, &has_spare, &spare);
            double z2 = rand_normal(&rng, &has_spare, &spare);
            double ad_s = ad[i] * (1.0 + sigma_ad[i] * z1);
            double ef_s = ef[i] * (1.0 + sigma_ef[i] * z2);
            if (ad_s < 0.0) ad_s = 0.0;
            if (ef_s < 0.0) ef_s = 0.0;
            e_tot += ad_s * ef_s;
        }
        if (e_tot > free_quota_tco2) breach_count++;

        double zp = rand_normal(&rng, &has_spare, &spare);
        double p = price_mean + price_std * zp;
        if (p < 10.0) p = 10.0;
        double gap = e_tot - free_quota_tco2;
        double c_wan = (gap > 0.0 ? gap : 0.0) * p / 10000.0;

        sum_em += e_tot;
        sum_em2 += e_tot * e_tot;
        sum_cost += c_wan;
        sum_cost2 += c_wan * c_wan;

        int eb = (int)((e_tot - e_min) * e_inv);
        if (eb < 0) eb = 0; else if (eb > 2047) eb = 2047;
        e_hist[eb]++;

        int cb = (int)(c_wan * c_inv);
        if (cb < 0) cb = 0; else if (cb > 2047) cb = 2047;
        c_hist[cb]++;
    }

    double em_mean = sum_em / n_sims;
    double em_var = sum_em2 / n_sims - em_mean * em_mean;
    double cost_mean = sum_cost / n_sims;
    double cost_var = sum_cost2 / n_sims - cost_mean * cost_mean;

    /* Extract O(1) quantiles from 2048-bin histograms */
    int t05 = (int)(0.05 * n_sims), t50 = (int)(0.50 * n_sims), t95 = (int)(0.95 * n_sims);
    int cum = 0;
    double e05 = e_min, e50 = base_e, e95 = e_max;
    double e_step = (e_max - e_min) / 2048.0;
    for (int b = 0; b < 2048; ++b) {
        int prev = cum;
        cum += e_hist[b];
        double mid = e_min + (b + 0.5) * e_step;
        if (prev < t05 && cum >= t05) e05 = mid;
        if (prev < t50 && cum >= t50) e50 = mid;
        if (prev < t95 && cum >= t95) { e95 = mid; break; }
    }

    cum = 0;
    double c05 = 0.0, c50 = cost_mean, c95 = c_max;
    double c_step = c_max / 2048.0;
    double tail_sum = 0.0;
    int tail_cnt = 0;
    for (int b = 0; b < 2048; ++b) {
        int prev = cum;
        cum += c_hist[b];
        double mid = (b + 0.5) * c_step;
        if (prev < t05 && cum >= t05) c05 = mid;
        if (prev < t50 && cum >= t50) c50 = mid;
        if (prev < t95 && cum >= t95) c95 = mid;
        if (cum > t95) {
            tail_sum += mid * c_hist[b];
            tail_cnt += c_hist[b];
        }
    }

    out_stats[0] = em_mean;
    out_stats[1] = sqrt(em_var > 0.0 ? em_var : 0.0);
    out_stats[2] = e05;
    out_stats[3] = e50;
    out_stats[4] = e95;
    out_stats[5] = (double)breach_count / (double)n_sims;

    out_stats[6] = cost_mean;
    out_stats[7] = sqrt(cost_var > 0.0 ? cost_var : 0.0);
    out_stats[8] = c05;
    out_stats[9] = c50;
    out_stats[10] = c95;
    out_stats[11] = tail_cnt > 0 ? tail_sum / tail_cnt : c95;
}
