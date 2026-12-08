
import { initializeApp } from "https://www.gstatic.com/firebasejs/12.6.0/firebase-app.js";

import {
  getAuth,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signOut,
  onAuthStateChanged
} from "https://www.gstatic.com/firebasejs/12.6.0/firebase-auth.js";

// QUANTUMedu Firebase Configuration
const firebaseConfig = {
  apiKey: "WEKA_API_KEY_HAPA",
  authDomain: "WEKA_AUTH_DOMAIN_HAPA",
  projectId: "quantumedu-cf634",
  storageBucket: "WEKA_STORAGE_BUCKET_HAPA",
  messagingSenderId: "WEKA_MESSAGING_SENDER_ID_HAPA",
  appId: "WEKA_APP_ID_HAPA"
};

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const auth = getAuth(app);

// Register student
function registerStudent(email, password) {
  return createUserWithEmailAndPassword(auth, email, password);
}

// Login student
function loginStudent(email, password) {
  return signInWithEmailAndPassword(auth, email, password);
}

// Logout student
function logoutStudent() {
  return signOut(auth);
}

// Monitor login status
function monitorLogin(callback) {
  return onAuthStateChanged(auth, callback);
}

export {
  auth,
  registerStudent,
  loginStudent,
  logoutStudent,
  monitorLogin
};
