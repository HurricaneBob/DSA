#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DAYS 6
#define PERIODS 6
#define SLOTS (DAYS * PERIODS)
#define MAX_NAME 50

typedef struct {
    char name[MAX_NAME];
    int slots[SLOTS];
    int credits;
    int meetings;    // number of periods/week this course occupies -- name kept
                      // unchanged from the original file so nothing else breaks
    int difficulty;
} CCourse;

typedef struct {
    int occupied[SLOTS];
    int excludeDay[DAYS];
    int excludePeriod[PERIODS];
} CConstraints;

// Shared by both ranking strategies. `ratio` is used by greedySchedule
// (credits-per-period), `difficulty` is used by easySchedule.
typedef struct {
    int index;
    double ratio;
    int difficulty;
} RankedCourse;

static int cmpRanked(const void *a, const void *b) {
    const RankedCourse *r1 = (const RankedCourse *)a;
    const RankedCourse *r2 = (const RankedCourse *)b;
    if (r1->ratio < r2->ratio) return 1;
    if (r1->ratio > r2->ratio) return -1;
    return 0;
}

static int cmpDifficulty(const void *a, const void *b) {
    const RankedCourse *d1 = (const RankedCourse *)a;
    const RankedCourse *d2 = (const RankedCourse *)b;
    // Ascending: lower difficulty first (the "easy" schedule).
    if (d1->difficulty > d2->difficulty) return 1;
    if (d1->difficulty < d2->difficulty) return -1;
    return 0;
}

static int canPlace(const CCourse *c, const int *grid, const CConstraints *constraints) {
    for (int d = 0; d < DAYS; d++) {
        for (int p = 0; p < PERIODS; p++) {
            int idx = d * PERIODS + p;
            if (!c->slots[idx]) continue;
            if (constraints->excludeDay[d]) return 0;
            if (constraints->excludePeriod[p]) return 0;
            if (grid[idx]) return 0;
        }
    }
    return 1;
}

static void placeCourse(const CCourse *c, int *grid) {
    for (int i = 0; i < SLOTS; i++) {
        if (c->slots[i]) grid[i] = 1;
    }
}

int greedySchedule(CCourse *courses, int courseCount, CConstraints *constraints, int *selectedOut) {
    if (courseCount <= 0) return 0;

    RankedCourse *ranked = malloc(sizeof(RankedCourse) * courseCount);
    if (!ranked) return 0;

    int rankedCount = 0;
    for (int i = 0; i < courseCount; i++) {
        if (courses[i].meetings <= 0) continue;
        ranked[rankedCount].index = i;
        ranked[rankedCount].ratio = (double)courses[i].credits / (double)courses[i].meetings;
        rankedCount++;
    }

    qsort(ranked, rankedCount, sizeof(RankedCourse), cmpRanked);

    int grid[SLOTS];
    memcpy(grid, constraints->occupied, sizeof(grid));

    int selectedCount = 0;
    for (int r = 0; r < rankedCount; r++) {
        int i = ranked[r].index;
        if (canPlace(&courses[i], grid, constraints)) {
            placeCourse(&courses[i], grid);
            selectedOut[selectedCount] = i;
            selectedCount++;
        }
    }

    free(ranked);
    return selectedCount;
}

int easySchedule(CCourse *courses, int courseCount, CConstraints *constraints, int *selectedOut) {
    if (courseCount <= 0) return 0;

    RankedCourse *ranked = malloc(sizeof(RankedCourse) * courseCount);
    if (!ranked) return 0;

    int rankedCount = 0;
    for (int i = 0; i < courseCount; i++) {
        if (courses[i].meetings <= 0) continue; // still can't schedule a 0-slot course
        ranked[rankedCount].index = i;
        ranked[rankedCount].difficulty = courses[i].difficulty;
        rankedCount++;
    }

    qsort(ranked, rankedCount, sizeof(RankedCourse), cmpDifficulty);

    int grid[SLOTS];
    memcpy(grid, constraints->occupied, sizeof(grid));

    int selectedCount = 0;
    for (int r = 0; r < rankedCount; r++) {
        int i = ranked[r].index;
        if (canPlace(&courses[i], grid, constraints)) {
            placeCourse(&courses[i], grid);
            selectedOut[selectedCount] = i;
            selectedCount++;
        }
    }

    free(ranked);
    return selectedCount;
}
