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

// Show only the submissions matching the typed name
async function loadMine() {
  const name = document.getElementById("my-name").value.trim().toLowerCase();
  const subs = await (await fetch("/submissions")).json();
  const labs = await namesById("/labs", "title");
  const list = document.getElementById("my-list");
  list.innerHTML = "";
  subs
    .filter((s) => s.student_name.trim().toLowerCase() === name)
    .forEach((s) => {
      const li = document.createElement("li");
      li.textContent = `${labs[s.lab_id]} [${s.status}]` +
        (s.grade !== null ? `, grade: ${s.grade} (${s.feedback})` : "");
      list.appendChild(li);
    });
}

document.getElementById("my-name").addEventListener("input", loadMine);
document.getElementById("my-name").form.addEventListener("submit", (e) => e.preventDefault());

document.getElementById("submission-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const lab_id = parseInt(document.getElementById("sub-lab-id").value);
  const student_name = document.getElementById("sub-student").value;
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
    body: JSON.stringify({ lab_id, student_name, file_or_link }),
  });

  if (res.ok) {
    e.target.reset();
    loadMine();
  } else {
    const err = await res.json();
    alert(err.detail || "Failed to submit");
  }
});

loadLabs();