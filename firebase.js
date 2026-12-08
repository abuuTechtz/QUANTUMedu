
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
  apiKey: "AIzaSyCVxYk6XF1oPjh5VcfxDdmFf7Gnfnp3d0M",
  authDomain: "quantumedu-cf634.firebaseapp.com",
  projectId: "quantumedu-cf634",
  storageBucket: "quantumedu-cf634.firebasestorage.app",
  messagingSenderId: ""274505652047",
  appId: ""1:274505652047:web:88982f53ce23b548e7973a"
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
