/* fannkuch-redux, Benchmarks Game definition: prefix reversals over all permutations.
 *
 * Usage: prog N, with 1 <= N <= MAX_N. MAX_N is the largest size registered in
 * algorithms/fannkuch-redux.json. Anything else is rejected with exit status 2
 * before any array is touched. */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

#define MAX_N 12

static int parse_n(const char *s) {
  char *end;
  long v;
  if (s == NULL || s[0] < '0' || s[0] > '9') return -1; /* digits only: no sign, space or text */
  errno = 0;
  v = strtol(s, &end, 10);
  if (errno != 0 || *end != '\0' || v < 1 || v > MAX_N) return -1;
  return (int)v;
}

int main(int argc, char **argv) {
  int n = argc == 2 ? parse_n(argv[1]) : -1;
  if (n < 0) {
    /* execve may start a program with argc == 0 (argv[0] == NULL), and Linux 5.18+ turns that into
     * argc == 1 with argv[0] == "". Either way there is no usable program name. */
    const char *prog = argc > 0 && argv[0] != NULL && argv[0][0] != '\0' ? argv[0] : "fannkuchredux";
    fprintf(stderr, "usage: %s N, where N is an integer from 1 to %d\n", prog, MAX_N);
    return 2;
  }
  int perm1[MAX_N], perm[MAX_N], count[MAX_N];
  int max_flips = 0, r = n;
  long perm_count = 0; /* wide counter: only its parity is used, but a signed int overflow is undefined */
  long checksum = 0;
  for (int i = 0; i < n; i++) perm1[i] = i;
  for (;;) {
    while (r != 1) {
      count[r - 1] = r;
      r--;
    }
    for (int i = 0; i < n; i++) perm[i] = perm1[i];
    int flips = 0, k;
    while ((k = perm[0]) != 0) {
      for (int i = 0, j = k; i < j; i++, j--) {
        int t = perm[i];
        perm[i] = perm[j];
        perm[j] = t;
      }
      flips++;
    }
    if (flips > max_flips) max_flips = flips;
    checksum += perm_count % 2 == 0 ? flips : -flips;
    for (;;) {
      if (r == n) {
        printf("%ld\nPfannkuchen(%d) = %d\n", checksum, n, max_flips);
        return 0;
      }
      int first = perm1[0];
      for (int i = 0; i < r; i++) perm1[i] = perm1[i + 1];
      perm1[r] = first;
      if (--count[r] > 0) break;
      r++;
    }
    perm_count++;
  }
}
