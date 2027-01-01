// Turn an ID into a readable name
async function namesById(url, field) {
  const items = await (await fetch(url)).json();
  return Object.fromEntries(items.map((i) => [i.id, i[field]]));
}

const LIST_PREVIEW_LIMIT = 1;
const SUBMISSION_PAGE_SIZE = 10;
let submissionsPage = 1;

function renderExpandableList(items, list, button, emptyMessage, renderItem) {
  let expanded = false;

  function render() {
    const visibleItems = expanded ? items : items.slice(0, LIST_PREVIEW_LIMIT);
    const children = visibleItems.length
      ? visibleItems.map(renderItem)
      : [emptyState(emptyMessage)];
    list.replaceChildren(...children);
    button.hidden = items.length <= LIST_PREVIEW_LIMIT;
    button.textContent = expanded ? "Show less" : "Show more";
    button.setAttribute("aria-expanded", String(expanded));
  }

  button.onclick = () => {
    expanded = !expanded;
    render();
  };
  render();
}

// ---- Courses ----
async function loadCourses() {
  const res = await fetch("/courses");
  const courses = (await res.json()).sort((first, second) => second.id - first.id);
  const list = document.getElementById("course-list");
  document.getElementById("course-count").textContent = courses.length;
  const select = document.getElementById("lab-course-id");
  select.innerHTML = '<option value="">Choose a course</option>';
  const courseFilter = document.getElementById("submission-course-filter");
  const selectedCourse = courseFilter.value;
  courseFilter.innerHTML = '<option value="">All courses</option>';
  courses.forEach((c) => {
    select.add(new Option(`${c.code}: ${c.name}`, c.id));
    courseFilter.add(new Option(`${c.code}: ${c.name}`, c.id));
  });
  if (courses.some((course) => String(course.id) === selectedCourse)) {
    courseFilter.value = selectedCourse;
  }
  renderExpandableList(
    courses,
    list,
    document.getElementById("course-show-more"),
    "No courses yet. Add your first course above.",
    (c) => {
      const li = document.createElement("li");
      li.className = "list-item";
      const title = document.createElement("p");
      title.className = "item-title";
      title.textContent = c.code;
      const meta = document.createElement("p");
      meta.className = "item-meta";
      meta.textContent = c.name;
      li.append(title, meta);
      return li;
    },
  );
}

document.getElementById("course-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = document.getElementById("course-name").value;
  const code = document.getElementById("course-code").value;

  const res = await fetch("/courses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, code }),
  });

  if (res.ok) {
    e.target.reset();
    loadCourses();
  } else {
    const err = await res.json();
    alert(err.detail || "Failed to add course");
  }
});

// ---- Labs ----
async function loadLabs() {
  const res = await fetch("/labs");
  const labs = (await res.json()).sort((first, second) => second.id - first.id);
  const courses = await namesById("/courses", "name");
  const list = document.getElementById("lab-list");
  document.getElementById("lab-count").textContent = labs.length;
  const labFilter = document.getElementById("submission-lab-filter");
  const selectedLab = labFilter.value;
  labFilter.innerHTML = '<option value="">All labs</option>';
  labs.forEach((lab) => {
    labFilter.add(
      new Option(
        `${lab.title} (${courses[lab.course_id] || "Course"})`,
        lab.id,
      ),
    );
  });
  if (labs.some((lab) => String(lab.id) === selectedLab)) {
    labFilter.value = selectedLab;
  }
  renderExpandableList(
    labs,
    list,
    document.getElementById("lab-show-more"),
    "No labs yet. Add a lab to start collecting work.",
    (l) => {
      const li = document.createElement("li");
      li.className = "list-item";
      const title = document.createElement("p");
      title.className = "item-title";
      title.textContent = l.title;
      const meta = document.createElement("p");
      meta.className = "item-meta";
      meta.textContent = `${courses[l.course_id] || "Course"} · Due ${l.deadline}`;
      li.append(title, meta);
      return li;
    },
  );
}

document.getElementById("lab-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = document.getElementById("lab-title").value;
  const deadline = document.getElementById("lab-deadline").value;
  const course_id = parseInt(document.getElementById("lab-course-id").value);

  const res = await fetch("/labs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, deadline, course_id }),
  });

  if (res.ok) {
    e.target.reset();
    loadLabs();
  } else {
    const err = await res.json();
    alert(err.detail || "Failed to add lab");
  }
});

// ---- Submissions ----
async function loadSubmissions() {
  const params = new URLSearchParams({
    page: String(submissionsPage),
    page_size: String(SUBMISSION_PAGE_SIZE),
    status: document.getElementById("submission-status-filter").value,
  });
  const courseId = document.getElementById("submission-course-filter").value;
  const labId = document.getElementById("submission-lab-filter").value;
  const studentName = document.getElementById("submission-student-filter").value.trim();
  if (courseId) params.set("course_id", courseId);
  if (labId) params.set("lab_id", labId);
  if (studentName) params.set("student", studentName);

  const message = document.getElementById("submission-filter-message");
  message.hidden = true;
  const res = await fetch(`/teacher/submissions?${params}`);
  if (!res.ok) {
    message.textContent = `Could not load submissions (HTTP ${res.status}).`;
    message.hidden = false;
    return;
  }

  const result = await res.json();
  const labs = await namesById("/labs", "title");
  const ungraded = result.items.filter((submission) => submission.grade === null);
  const graded = result.items.filter((submission) => submission.grade !== null);
  const ungradedList = document.getElementById("ungraded-submission-list");
  const gradedList = document.getElementById("graded-submission-list");

  document.getElementById("pending-count").textContent = result.pending_total;
  document.getElementById("ungraded-count").textContent = result.ungraded_count;
  document.getElementById("graded-count").textContent = result.graded_count;
  ungradedList.replaceChildren(...ungraded.map((submission) =>
    renderSubmission(submission, labs[submission.lab_id])));
  gradedList.replaceChildren(...graded.map((submission) =>
    renderSubmission(submission, labs[submission.lab_id])));

  if (!ungraded.length) {
    const emptyMessage = result.ungraded_count
      ? "No ungraded submissions on this page."
      : "No ungraded submissions match these filters.";
    ungradedList.appendChild(emptyState(emptyMessage));
  }
  if (!graded.length) {
    const emptyMessage = result.graded_count
      ? "No graded submissions on this page."
      : "No graded submissions match these filters.";
    gradedList.appendChild(emptyState(emptyMessage));
  }

  submissionsPage = result.page;
  const pagination = document.getElementById("submission-pagination");
  pagination.hidden = result.total_pages <= 1;
  document.getElementById("submission-page-info").textContent =
    `Page ${result.page} of ${result.total_pages} · ${result.total} submissions`;
  document.getElementById("previous-submissions-page").disabled =
    result.page <= 1;
  document.getElementById("next-submissions-page").disabled =
    result.page >= result.total_pages;
}

document.getElementById("submission-filter-form").addEventListener("submit", (event) => {
  event.preventDefault();
  submissionsPage = 1;
  loadSubmissions();
});

document.getElementById("clear-submission-filters").addEventListener("click", () => {
  document.getElementById("submission-filter-form").reset();
  submissionsPage = 1;
  loadSubmissions();
});

document.getElementById("previous-submissions-page").addEventListener("click", () => {
  submissionsPage = Math.max(1, submissionsPage - 1);
  loadSubmissions();
});

document.getElementById("next-submissions-page").addEventListener("click", () => {
  submissionsPage += 1;
  loadSubmissions();
});

function renderSubmission(submission, labTitle) {
  const item = document.createElement("li");
  item.className = "list-item";
  const heading = document.createElement("div");
  heading.className = "item-heading";
  const title = document.createElement("h3");
  title.className = "item-title";
  title.textContent = submission.student_name || "Student";
  const status = document.createElement("span");
  status.className =
    `status${submission.status === "graded" ? " status-graded" : ""}`;
  status.textContent = submission.status;
  heading.append(title, status);
  const lab = document.createElement("p");
  lab.className = "item-meta";
  lab.textContent = labTitle || "Lab";
  item.append(heading, lab, makeWorkLink(submission.file_or_link));

  if (submission.grade === null) {
    item.appendChild(makeGradeForm(submission.id));
  } else {
    item.appendChild(createGradeResult(submission.grade, submission.grade_scale));
    if (submission.feedback) {
      const feedback = document.createElement("p");
      feedback.className = "feedback";
      feedback.textContent = submission.feedback;
      item.appendChild(feedback);
    }
    if (submission.grade_scale !== 5) {
      item.appendChild(makeGradeForm(submission.id, true));
    }
  }

  return item;
}

function emptyState(message) {
  const item = document.createElement("li");
  item.className = "empty-state";
  item.textContent = message;
  return item;
}

// The student's work: clickable if it is a web address or an uploaded file
function makeWorkLink(work) {
  const box = document.createElement("div");
  box.className = "item-meta";
  if (/^(https?:\/\/|\/uploads\/)/.test(work)) {
    const a = document.createElement("a");
    a.href = encodeURI(work).replace(/#/g, "%23");
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = work.startsWith("/uploads/")
      ? `Open file: ${work.slice("/uploads/".length)}`
      : work;
    box.appendChild(a);
  } else {
    box.textContent = `Work: ${work}`;
  }
  return box;
}

// Small form under each ungraded submission
function makeGradeForm(id, isLegacy = false) {
  const form = document.createElement("form");
  form.className = "grade-form";
  form.innerHTML = `
    ${isLegacy ? '<p class="item-meta">Enter a new score on the 0–5 scale to replace this legacy grade.</p>' : ""}
    <div class="form-field">
      <label for="grade-${id}">Grade (0–5)</label>
      <select id="grade-${id}" name="grade" required>
        <option value="">Choose a score</option>
        <option value="5">5 — Excellent (Pass)</option>
        <option value="4">4 — Good (Pass)</option>
        <option value="3">3 — Acceptable (Pass)</option>
        <option value="2">2 — Fail</option>
        <option value="1">1 — Fail</option>
        <option value="0">0 — Fail</option>
      </select>
    </div>
    <div class="form-field">
      <label for="feedback-${id}">Feedback</label>
      <input id="feedback-${id}" type="text" name="feedback" required>
    </div>
    <button type="submit">Save grade</button>`;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch(`/submissions/${id}/grade`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        grade: parseInt(form.elements.grade.value),
        feedback: form.elements.feedback.value,
      }),
    });

    if (res.ok) {
      loadSubmissions();
    } else {
      alert("Failed to save grade");
    }
  });

  return form;
}

setupAuth("teacher", false).then((authenticated) => {
  if (authenticated) {
    Promise.all([loadCourses(), loadLabs()]).then(loadSubmissions);
  }
});