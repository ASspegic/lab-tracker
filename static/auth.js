async function setupAuth(expectedRole, allowRegistration) {
  const authPanel = document.getElementById("auth-panel");
  const appContent = document.getElementById("app-content");
  const message = document.getElementById("auth-message");
  const logoutButton = document.getElementById("logout-button");

  async function currentSession() {
    const response = await fetch("/auth/me");
    if (response.status === 401) {
      return null;
    }
    if (!response.ok) {
      message.textContent = "Could not verify your session. Please try again.";
      return null;
    }
    return response.json();
  }

  async function showSession() {
    const user = await currentSession();
    if (user && user.role === expectedRole) {
      document.getElementById("current-user").textContent = user.name;
      authPanel.hidden = true;
      appContent.hidden = false;
      logoutButton.hidden = false;
      return true;
    }

    authPanel.hidden = false;
    appContent.hidden = true;
    if (user) {
      message.textContent = `Signed in as ${user.role}. Log out to use this page as a ${expectedRole}.`;
      logoutButton.hidden = false;
    }
    return false;
  }

  document.getElementById("login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const response = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.getElementById("login-email").value,
        password: document.getElementById("login-password").value,
      }),
    });
    if (response.ok) {
      window.location.reload();
    } else {
      message.textContent = (await response.json()).detail || "Sign in failed";
    }
  });

  const registerForm = document.getElementById("register-form");
  if (allowRegistration && registerForm) {
    registerForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const response = await fetch("/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("register-name").value,
          email: document.getElementById("register-email").value,
          password: document.getElementById("register-password").value,
        }),
      });
      if (response.ok) {
        window.location.reload();
      } else {
        message.textContent = (await response.json()).detail || "Registration failed";
      }
    });
  }

  logoutButton.addEventListener("click", async () => {
    await fetch("/auth/logout", { method: "POST" });
    window.location.reload();
  });

  return showSession();
}

function createGradeResult(grade, gradeScale) {
  const result = document.createElement("span");
  result.className = "grade-result";

  if (gradeScale !== 5) {
    result.classList.add("grade-legacy");
    result.textContent = `Legacy grade: ${grade}/100 (not converted)`;
    return result;
  }

  const labels = {
    0: ["Fail", "grade-failed"],
    1: ["Fail", "grade-failed"],
    2: ["Fail", "grade-failed"],
    3: ["Acceptable · Pass", "grade-acceptable"],
    4: ["Good · Pass", "grade-good"],
    5: ["Excellent · Pass", "grade-excellent"],
  };
  const gradeDetails = labels[grade];

  if (!gradeDetails) {
    result.classList.add("grade-legacy");
    result.textContent = `Unrecognized grade: ${grade}`;
    return result;
  }

  result.classList.add(gradeDetails[1]);
  result.textContent = `${grade} · ${gradeDetails[0]}`;
  return result;
}
