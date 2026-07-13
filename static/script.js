document.addEventListener("DOMContentLoaded", () => {
    placeCourses(courses);
    setupSelection();
});

function placeCourses(courses) {
    for (const course of courses) {
        const day = course.day;
        const period = course.period;

        const cell = document.querySelector(
            `#schedule-table td[data-day="${day}"][data-period="${period}"]`
        );

        if (!cell) {
            console.warn(`No schedule cell for ${course.name}: day="${day}", period="${period}"`);
            continue;
        }

        renderCourseInCell(cell, course);
    }
}

function renderCourseInCell(cell, course) {
    cell.classList.remove("empty-slot");
    cell.classList.add("event-slot");
    cell.dataset.name = course.name;

    if (recentNames.includes(course.name)) {
        cell.classList.add("recent-slot");
    }

    const titleDiv = document.createElement("div");
    titleDiv.className = "event-title";
    titleDiv.textContent = course.name;

    const timeDiv = document.createElement("div");
    timeDiv.className = "event-time";

    const teacherDiv = document.createElement("div");
    teacherDiv.className = "event-teacher";
    teacherDiv.textContent = course.teacher;

    cell.replaceChildren(titleDiv, timeDiv, teacherDiv);
}

function setupSelection() {
    const table = document.getElementById("schedule-table");
    const selectedNameInput = document.getElementById("selected-name");
    const selectedNameInfoInput = document.getElementById("selected-name-info");
    const deleteBtn = document.getElementById("delete-btn");
    const infoBtn = document.getElementById("info-btn");

    table.addEventListener("click", (event) => {
        const cell = event.target.closest("td.event-slot");
        if (!cell) return;

        table.querySelectorAll("td.event-slot.selected-slot").forEach(c => {
            c.classList.remove("selected-slot");
        });
        cell.classList.add("selected-slot");

        const name = cell.dataset.name;
        selectedNameInput.value = name;
        selectedNameInfoInput.value = name;

        deleteBtn.disabled = false;
        infoBtn.disabled = false;
    });
}
