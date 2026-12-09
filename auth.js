
import {
  registerStudent,
  loginStudent,
  logoutStudent,
  monitorLogin
} from "./firebase.js";

const authSection = document.getElementById("authSection");
const protectedContent = document.getElementById("protectedContent");
const loginSection = document.getElementById("loginSection");
const registerSection = document.getElementById("registerSection");
const message = document.getElementById("authMessage");

function showMessage(text, error = false) {
  message.textContent = text;
  message.style.color = error ? "#dc2626" : "#15803d";
}

function showLogin() {
  authSection.hidden = false;
  authSection.style.display = "flex";
  protectedContent.hidden = true;
  loginSection.hidden = false;
  registerSection.hidden = true;
  showMessage("");
}

function showRegister() {
  authSection.hidden = false;
  authSection.style.display = "flex";
  protectedContent.hidden = true;
  loginSection.hidden = true;
  registerSection.hidden = false;
  showMessage("");
}

function showDashboard(user) {
  authSection.hidden = true;
  protectedContent.hidden = false;
  document.getElementById("studentEmail").textContent = user.email;
}

document.getElementById("showRegister").addEventListener("click", showRegister);
document.getElementById("showLogin").addEventListener("click", showLogin);

document.getElementById("registerForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const email = document.getElementById("registerEmail").value.trim();
  const password = document.getElementById("registerPassword").value;

  try {
    showMessage("Creating your account...");
    await registerStudent(email, password);
    showMessage("Account created successfully!");
  } catch (error) {
    showMessage(getErrorMessage(error.code), true);
  }
});

document.getElementById("loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const email = document.getElementById("loginEmail").value.trim();
  const password = document.getElementById("loginPassword").value;

  try {
    showMessage("Logging in...");
    await loginStudent(email, password);
    showMessage("Login successful!");
  } catch (error) {
    showMessage(getErrorMessage(error.code), true);
  }
});

document.getElementById("logoutButton").addEventListener("click", async () => {
  try {
    await logoutStudent();
  } catch (error) {
    showMessage("Could not log out. Please try again.", true);
  }
});

function getErrorMessage(code) {
  const errors = {
    "auth/email-already-in-use": "This email is already registered.",
    "auth/invalid-email": "Please enter a valid email.",
    "auth/weak-password": "Password must have at least 6 characters.",
    "auth/invalid-credential": "Incorrect email or password.",
    "auth/network-request-failed": "Check your internet connection.",
    "auth/too-many-requests": "Too many attempts. Try again later."
  };

  return errors[code] || "Something went wrong. Please try again.";
}

monitorLogin((user) => {
  if (user) {
    showDashboard(user);
  } else {
    showLogin();
  }
});
