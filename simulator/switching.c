// Do the rules for switching an area to version 2 work, when all a node has to go by is the adverts it happens to receive?
//
//   make switching && ./switching
//
// Follows one node for three years, many times over. Around it are some repeaters, each sending an advert every 47 hours, one in
// four of them as version 2. Each repeater's adverts get through with a fixed chance of its own, between 30 and 100%. Version 2
// adverts get through less often by a given factor, because repeaters that are not ready drop them.
//
// The question is what chance does to rules like those in ../reference/cpp/mcv2_activation.h. A good rule turns on soon when
// version 2 gets through as well as version 1, stays on, and hardly ever turns on when much less gets through.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DAYS (3 * 365)
#define LIVES 600                  // simulated nodes per case
#define ADVERT_HOURS 47
#define NATIVE_EVERY 4

typedef struct { const char *name; int window, days_on, days_off, min_native, on, off; } Rule;

static const Rule RULES[] = {
    {"proposed", 28, 7, 7, 30, 90, 75},
    {"proposal draft 2", 7, 7, 1, 50, 95, 85},
    {"proposed; one bad day is enough", 28, 7, 1, 30, 90, 75},
};
static const int REPEATERS[] = {10, 15, 40, 80};
static const int ARRIVES[] = {100, 90, 80, 70, 50};     // version 2 adverts that get through, for each 100 of version 1

static uint64_t rng;
static double uniform(void) {
  rng ^= rng << 13;
  rng ^= rng >> 7;
  rng ^= rng << 17;
  return (rng >> 11) / 9007199254740992.0;
}

typedef struct { int first_on, days_on, fallbacks; } Life;     // first_on: day it first turned on, 0 = never

static Life live(const Rule *rule, int repeaters, double factor) {
  int native[DAYS] = {0}, plain[DAYS] = {0};                  // received per day
  for (int i = 0; i < repeaters; i++) {
    double gets_through = .3 + .7 * uniform(), hour = ADVERT_HOURS * uniform();
    for (int n = NATIVE_EVERY * uniform(); hour < DAYS * 24; n++, hour += ADVERT_HOURS) {
      int is_native = n % NATIVE_EVERY == 0;
      if (uniform() < gets_through * (is_native ? factor : 1)) (is_native ? native : plain)[(int)hour / 24]++;
    }
  }
  Life life = {0, 0, 0};
  int on = 0, in_a_row = 0, natives = 0, plains = 0;
  for (int day = 0; day < DAYS; day++) {
    natives += native[day];
    plains += plain[day];
    if (day >= rule->window) { natives -= native[day - rule->window]; plains -= plain[day - rule->window]; }
    double arriving = plains ? 100. * natives * (NATIVE_EVERY - 1) / plains : 0;
    int speaks_for_change = plains && (on ? arriving < rule->off : natives >= rule->min_native && arriving >= rule->on);
    in_a_row = speaks_for_change ? in_a_row + 1 : 0;
    life.days_on += on;
    if (in_a_row < (on ? rule->days_off : rule->days_on)) continue;
    if (on) life.fallbacks++;
    else if (!life.first_on) life.first_on = day + 1;
    on = !on;
    in_a_row = 0;
  }
  return life;
}

static int by_value(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }

int main(void) {
  printf("rule,repeaters_heard,v2_arrives_percent,ever_on_percent,median_days_until_on,time_on_percent,fallbacks_per_year_on\n");
  for (size_t r = 0; r < sizeof RULES / sizeof *RULES; r++)
    for (size_t n = 0; n < sizeof REPEATERS / sizeof *REPEATERS; n++)
      for (size_t a = 0; a < sizeof ARRIVES / sizeof *ARRIVES; a++) {
        int first[LIVES], turned_on = 0;
        double days_on = 0, fallbacks = 0;
        rng = 88172645463325252ULL + 1000003ULL * (n * 10 + a);            // every rule faces the same luck
        for (int i = 0; i < 20; i++) uniform();
        for (int k = 0; k < LIVES; k++) {
          Life life = live(&RULES[r], REPEATERS[n], ARRIVES[a] / 100.);
          if (life.first_on) first[turned_on++] = life.first_on;
          days_on += life.days_on;
          fallbacks += life.fallbacks;
        }
        qsort(first, turned_on, sizeof *first, by_value);
        printf("%s,%d,%d,%.0f,", RULES[r].name, REPEATERS[n], ARRIVES[a], 100. * turned_on / LIVES);
        if (turned_on) printf("%d", first[turned_on / 2]);
        printf(",%.1f,%.2f\n", 100 * days_on / LIVES / DAYS, days_on ? fallbacks / (days_on / 365) : 0);
      }
  return 0;
}
