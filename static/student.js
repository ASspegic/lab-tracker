// Turn an ID into a readable name
async function namesById(url, field) {
  const items = await (await fetch(url)).json();
  return Object.fromEntries(items.map((i) => [i.id, i[field]]));
}

async function loadLabs() {
  const labs = await (await fetch("/labs")).json();
  const select = document.getElementById("sub-lab-id");
  select.innerHTML = '<option value="">Choose a lab</option>';
  labs.forEach((l) => select.add(new Option(`${l.title} (due ${l.deadline})`, l.id)));
}

// The API returns only submissions owned by the signed-in student.
async function loadMine() {
  const subs = await (await fetch("/submissions")).json();
  const labs = await namesById("/labs", "title");
  const list = document.getElementById("my-list");
  list.innerHTML = "";
  const graded = subs.filter((submission) => submission.grade !== null).length;
  document.getElementById("submission-count").textContent = subs.length;
  document.getElementById("student-pending-count").textContent = subs.length - graded;
  document.getElementById("graded-count").textContent = graded;
  subs.forEach((s) => {
    const li = document.createElement("li");
    li.className = "list-item";
    const heading = document.createElement("div");
    heading.className = "item-heading";
    const title = document.createElement("h3");
    title.className = "item-title";
    title.textContent = labs[s.lab_id] || "Lab";
    const status = document.createElement("span");
    status.className = `status${s.status === "graded" ? " status-graded" : ""}`;
    status.textContent = s.status;
    heading.append(title, status);
    li.appendChild(heading);
    if (s.grade !== null) {
      const grade = document.createElement("p");
      grade.className = "item-meta";
      grade.textContent = `Grade: ${s.grade}`;
      li.appendChild(grade);
      if (s.feedback) {
        const feedback = document.createElement("p");
        feedback.className = "feedback";
        feedback.textContent = s.feedback;
        li.appendChild(feedback);
      }
    }
    list.appendChild(li);
  });
  if (!subs.length) {
    const empty = document.createElement("li");
    empty.className = "empty-state";
    empty.textContent = "No submissions yet. Choose a lab above to get started.";
    list.appendChild(empty);
  }
}

document.getElementById("submission-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const lab_id = parseInt(document.getElementById("sub-lab-id").value);
  let file_or_link = document.getElementById("sub-link").value.trim();

  // A chosen file is uploaded first, and its address is submitted
  const file = document.getElementById("sub-file").files[0];
  if (file) {
    const body = new FormData();
    body.append("file", file);
    const up = await fetch("/upload", { method: "POST", body });
    if (!up.ok) {
      alert((await up.json()).detail || "Upload failed");
      return;
    }
    file_or_link = (await up.json()).url;
  }
  if (!file_or_link) {
    alert("Choose a file or paste a link");
    return;
  }

  const res = await fetch("/submissions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lab_id, file_or_link }),
  });

  if (res.ok) {
    e.target.reset();
    loadMine();
  } else {
    const err = await res.json();
    alert(err.detail || "Failed to submit");
  }
});

setupAuth("student", true).then((authenticated) => {
  if (authenticated) {
    loadLabs();
    loadMine();
  }
});