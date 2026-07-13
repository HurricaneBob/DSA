import ctypes
import os

DAYS = 6
PERIODS = 6
SLOTS = DAYS * PERIODS
MAX_NAME = 50

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
DAY_TO_INDEX = {name: i for i, name in enumerate(DAY_NAMES)}


class CCourse(ctypes.Structure):
    _fields_ = [
        ("name", ctypes.c_char * MAX_NAME),
        ("slots", ctypes.c_int * SLOTS),
        ("credits", ctypes.c_int),
        ("meetings", ctypes.c_int),   # field name kept consistent with the C struct
        ("difficulty", ctypes.c_int),
    ]


class CConstraints(ctypes.Structure):
    _fields_ = [
        ("occupied", ctypes.c_int * SLOTS),
        ("excludeDay", ctypes.c_int * DAYS),
        ("excludePeriod", ctypes.c_int * PERIODS),
    ]


_lib_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "c_functions.so")
lib = ctypes.CDLL(_lib_path)

lib.greedySchedule.argtypes = [
    ctypes.POINTER(CCourse),
    ctypes.c_int,
    ctypes.POINTER(CConstraints),
    ctypes.POINTER(ctypes.c_int),
]
lib.greedySchedule.restype = ctypes.c_int

lib.easySchedule.argtypes = [
    ctypes.POINTER(CCourse),
    ctypes.c_int,
    ctypes.POINTER(CConstraints),
    ctypes.POINTER(ctypes.c_int),
]
lib.easySchedule.restype = ctypes.c_int


def slot_index(day, period):
    return day * PERIODS + period


def build_course_array(grouped_courses):
    """
    grouped_courses: list of dicts, one per distinct course name, e.g.
        {
            "name": "Math101",
            "credits": 3,
            "difficulty": 4,
            "meeting_slots": [(0, 0), (2, 2)],
            "rows": [ {...}, ... ]
        }
    """
    arr = (CCourse * len(grouped_courses))()
    for i, course in enumerate(grouped_courses):
        arr[i].name = course["name"].encode("utf-8")[:MAX_NAME - 1]
        arr[i].credits = course["credits"]
        arr[i].difficulty = course.get("difficulty") or 0  # NULL-safe: treat missing difficulty as 0

        slots = [0] * SLOTS
        for day_idx, period_idx in course["meeting_slots"]:
            slots[slot_index(day_idx, period_idx)] = 1
        arr[i].slots[:] = slots
        arr[i].meetings = sum(slots)
    return arr


def build_constraints(occupied_slots, exclude_days, exclude_periods):
    constraints = CConstraints()

    occupied = [0] * SLOTS
    for day_idx, period_idx in occupied_slots:
        occupied[slot_index(day_idx, period_idx)] = 1
    constraints.occupied[:] = occupied

    ex_day = [0] * DAYS
    for d in exclude_days:
        ex_day[d] = 1
    constraints.excludeDay[:] = ex_day

    ex_period = [0] * PERIODS
    for p in exclude_periods:
        ex_period[p] = 1
    constraints.excludePeriod[:] = ex_period

    return constraints


def c_greedy(grouped_courses, occupied_slots, exclude_days, exclude_periods):
    if not grouped_courses:
        return []
    course_array = build_course_array(grouped_courses)
    constraints = build_constraints(occupied_slots, exclude_days, exclude_periods)
    course_count = len(grouped_courses)
    selected_out = (ctypes.c_int * course_count)()
    selected_count = lib.greedySchedule(
        course_array, course_count, ctypes.byref(constraints), selected_out
    )
    return [grouped_courses[selected_out[i]] for i in range(selected_count)]


def c_easy(grouped_courses, occupied_slots, exclude_days, exclude_periods):
    if not grouped_courses:
        return []
    course_array = build_course_array(grouped_courses)
    constraints = build_constraints(occupied_slots, exclude_days, exclude_periods)
    course_count = len(grouped_courses)
    selected_out = (ctypes.c_int * course_count)()
    selected_count = lib.easySchedule(
        course_array, course_count, ctypes.byref(constraints), selected_out
    )
    return [grouped_courses[selected_out[i]] for i in range(selected_count)]
