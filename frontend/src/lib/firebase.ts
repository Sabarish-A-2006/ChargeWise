import { getApp, getApps, initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";

const firebaseConfig = {
  apiKey: "AIzaSyC0bkYzU0ioe0AkBtkPKYjQnqoMCRxjWv0",
  // Keep Firebase's redirect helper same-origin with the production site.
  // Vercel proxies /__/auth/* and /__/firebase/init.json to Firebase below.
  authDomain:
    window.location.hostname === "chargewise-pink.vercel.app"
      ? "chargewise-pink.vercel.app"
      : "chargewise-ai.firebaseapp.com",
  projectId: "chargewise-ai",
  storageBucket: "chargewise-ai.firebasestorage.app",
  messagingSenderId: "876386411208",
  appId: "1:876386411208:web:5f3d755c7b8ba5bc5f3bfd",
  measurementId: "G-Z6C442WQZR",
};

const firebaseApp = getApps().length ? getApp() : initializeApp(firebaseConfig);

export const firebaseAuth = getAuth(firebaseApp);
export const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });
