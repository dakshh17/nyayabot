#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXN 362880  /* 9! possible states */

typedef struct {
    int s[9];
    int h;
    int parent;  /* index of parent node, -1 for start */
} Node;

static Node nodes[MAXN];
static int pq[MAXN];        /* holds node indices, order preserved like a Python list */
static char seen[MAXN];     /* indexed by permutation rank */

static const int GOAL[9] = {1, 2, 3, 4, 5, 6, 7, 8, 0};
static int goal_pos[9];

/* Manhattan distance heuristic */
int h(const int *s) {
    int dist = 0;
    for (int i = 0; i < 9; i++) {
        int v = s[i];
        if (v == 0) continue;
        int gi = goal_pos[v];
        int r1 = i / 3, c1 = i % 3;
        int r2 = gi / 3, c2 = gi % 3;
        dist += abs(r1 - r2) + abs(c1 - c2);
    }
    return dist;
}

/* Rank a permutation of 0..8 into 0..362879 (Lehmer code) */
int rank_state(const int *s) {
    static const int fact[9] = {1, 1, 2, 6, 24, 120, 720, 5040, 40320};
    int r = 0;
    for (int i = 0; i < 9; i++) {
        int smaller = 0;
        for (int j = i + 1; j < 9; j++)
            if (s[j] < s[i]) smaller++;
        r += smaller * fact[8 - i];
    }
    return r;
}

int is_goal(const int *s) {
    return memcmp(s, GOAL, sizeof(GOAL)) == 0;
}

/* Returns index of goal node, or -1 if not found */
int gbfs(const int *start) {
    int count = 0;      /* number of nodes created */
    int pq_size = 0;

    memcpy(nodes[0].s, start, sizeof(int) * 9);
    nodes[0].h = h(start);
    nodes[0].parent = -1;
    count = 1;
    pq[pq_size++] = 0;
    seen[rank_state(start)] = 1;

    const int moves[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    while (pq_size > 0) {
        /* find lowest h (first one wins ties, same as Python) */
        int lowest = 0;
        for (int i = 1; i < pq_size; i++)
            if (nodes[pq[i]].h < nodes[pq[lowest]].h)
                lowest = i;

        int cur = pq[lowest];
        /* pop(lowest): shift the rest left to keep order */
        for (int i = lowest; i < pq_size - 1; i++)
            pq[i] = pq[i + 1];
        pq_size--;

        if (is_goal(nodes[cur].s))
            return cur;

        int z = 0;
        while (nodes[cur].s[z] != 0) z++;
        int r = z / 3, c = z % 3;

        for (int m = 0; m < 4; m++) {
            int nr = r + moves[m][0];
            int nc = c + moves[m][1];
            if (nr < 0 || nr >= 3 || nc < 0 || nc >= 3) continue;

            int nz = nr * 3 + nc;
            int ns[9];
            memcpy(ns, nodes[cur].s, sizeof(ns));
            int tmp = ns[z]; ns[z] = ns[nz]; ns[nz] = tmp;

            int rk = rank_state(ns);
            if (!seen[rk]) {
                seen[rk] = 1;
                memcpy(nodes[count].s, ns, sizeof(ns));
                nodes[count].h = h(ns);
                nodes[count].parent = cur;
                pq[pq_size++] = count;
                count++;
            }
        }
    }
    return -1;
}

int main(void) {
    for (int i = 0; i < 9; i++)
        goal_pos[GOAL[i]] = i;

    int start[9] = {1, 5, 2,
                    4, 8, 3,
                    0, 7, 6};

    int goal_idx = gbfs(start);
    if (goal_idx < 0) {
        printf("No solution found\n");
        return 1;
    }

    /* rebuild path from parent links */
    int path[MAXN];
    int len = 0;
    for (int i = goal_idx; i != -1; i = nodes[i].parent)
        path[len++] = i;

    for (int step = 0; step < len; step++) {
        int idx = path[len - 1 - step];
        int *s = nodes[idx].s;
        printf("Step %d (Manhattan Distance h = %d):\n", step, nodes[idx].h);
        printf("(%d, %d, %d)\n", s[0], s[1], s[2]);
        printf("(%d, %d, %d)\n", s[3], s[4], s[5]);
        printf("(%d, %d, %d)\n\n", s[6], s[7], s[8]);
    }
    return 0;
}