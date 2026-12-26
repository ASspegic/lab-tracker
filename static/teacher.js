// Turn an ID into a readable name
async function namesById(url, field) {
  const items = await (await fetch(url)).json();
  return Object.fromEntries(items.map((i) => [i.id, i[field]]));
}

// ---- Courses ----
async function loadCourses() {
  const res = await fetch("/courses");
  const courses = await res.json();
  const list = document.getElementById("course-list");
  list.innerHTML = "";
  const select = document.getElementById("lab-course-id");
  select.innerHTML = '<option value="">Choose a course</option>';
  courses.forEach((c) => {
    const li = document.createElement("li");
    li.textContent = `#${c.id} — ${c.code}: ${c.name}`;
    list.appendChild(li);
    select.add(new Option(`${c.code}: ${c.name}`, c.id));
  });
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
  const labs = await res.json();
  const courses = await namesById("/courses", "name");
  const list = document.getElementById("lab-list");
  list.innerHTML = "";
  labs.forEach((l) => {
    const li = document.createElement("li");
    li.textContent = `#${l.id} — ${l.title} (${courses[l.course_id]}, due ${l.deadline})`;
    list.appendChild(li);
  });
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
  const res = await fetch("/submissions");
  const subs = await res.json();
  const labs = await namesById("/labs", "title");
  const list = document.getElementById("submission-list");
  list.innerHTML = "";
  subs.forEach((s) => {
    const li = document.createElement("li");
    li.textContent = `#${s.id} — ${s.student_name} → ${labs[s.lab_id]} [${s.status}]` +
      (s.grade !== null ? ` — grade: ${s.grade}` : "");
    li.appendChild(makeWorkLink(s.file_or_link));
    if (s.grade === null) {
      li.appendChild(makeGradeForm(s.id));
    } else if (s.feedback) {
      li.append(` (${s.feedback})`);
    }
    list.appendChild(li);
  });
}

// The student's work: clickable if it is a web address or an uploaded file
function makeWorkLink(work) {
  const box = document.createElement("div");
  if (/^(https?:\/\/|\/uploads\/)/.test(work)) {
    const a = document.createElement("a");
    a.href = encodeURI(work).replace(/#/g, "%23");
    a.target = "_blank";
    a.textContent = work.startsWith("/uploads/") ? `Open file: ${work.slice(18)}` : work;
    box.appendChild(a);
  } else {
    box.textContent = `Work: ${work}`;
  }
  return box;
}

// Small form under each ungraded submission
function makeGradeForm(id) {
  const form = document.createElement("form");
  form.innerHTML = `
    <input type="number" name="grade" placeholder="Grade" min="0" max="100" required>
    <input type="text" name="feedback" placeholder="Feedback" required>
    <button type="submit">Grade</button>`;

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
    loadCourses();
    loadLabs();
    loadSubmissions();
  }
});