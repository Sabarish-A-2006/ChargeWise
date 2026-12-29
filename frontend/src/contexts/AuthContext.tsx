import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { getRedirectResult, signInWithPopup, signInWithRedirect, signOut } from "firebase/auth";
import { apiFetch, getStoredToken, setStoredToken } from "../lib/api";
import type { AuthResponse, User, UserPreference } from "../lib/types";
import { useTheme } from "./ThemeContext";
import { firebaseAuth, googleProvider } from "../lib/firebase";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string, timezone?: string) => Promise<void>;
  signInWithGooglePopup: () => Promise<void>;
  startGoogleRedirect: () => Promise<void>;
  completeGoogleRedirect: () => Promise<boolean>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  updatePreferences: (patch: Partial<UserPreference>) => Promise<UserPreference>;
  applyPreferences: (prefs: UserPreference) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => Boolean(getStoredToken()));
  const queryClient = useQueryClient();
  const { setTheme } = useTheme();

  const applyUser = useCallback(
    (nextUser: User | null) => {
      setUser(nextUser);
      if (nextUser?.preferences?.theme === "dark" || nextUser?.preferences?.theme === "light") {
        setTheme(nextUser.preferences.theme);
      }
    },
    [setTheme]
  );

  const refreshUser = useCallback(async () => {
    const activeToken = getStoredToken();
    if (!activeToken) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<User>("/api/auth/me");
      applyUser(me);
    } catch {
      setStoredToken(null);
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [applyUser]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const onUnauthorized = () => {
      setStoredToken(null);
      setToken(null);
      setUser(null);
      queryClient.clear();
    };
    window.addEventListener("chargewise:unauthorized", onUnauthorized);
    return () => window.removeEventListener("chargewise:unauthorized", onUnauthorized);
  }, [queryClient]);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<AuthResponse>("/api/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    applyUser(res.user);
    queryClient.clear();
  };

  const register = async (fullName: string, email: string, password: string, timezone?: string) => {
    const tz = timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    const res = await apiFetch<AuthResponse>("/api/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ full_name: fullName, email, password, timezone: tz }),
    });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    applyUser(res.user);
    queryClient.clear();
  };

  const exchangeFirebaseToken = useCallback(async (firebaseIdToken: string) => {
    const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    const res = await apiFetch<AuthResponse>("/api/auth/firebase", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ id_token: firebaseIdToken, timezone }),
    });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    applyUser(res.user);
    queryClient.clear();
  }, [applyUser, queryClient]);

  const signInWithGooglePopup = useCallback(async () => {
    const result = await signInWithPopup(firebaseAuth, googleProvider);
    await exchangeFirebaseToken(await result.user.getIdToken());
  }, [exchangeFirebaseToken]);

  const startGoogleRedirect = useCallback(async () => {
    await signInWithRedirect(firebaseAuth, googleProvider);
  }, []);

  const completeGoogleRedirect = useCallback(async () => {
    const result = await getRedirectResult(firebaseAuth);
    if (!result) return false;
    await exchangeFirebaseToken(await result.user.getIdToken());
    return true;
  }, [exchangeFirebaseToken]);

  const logout = async () => {
    try {
      if (getStoredToken()) {
        await apiFetch("/api/auth/logout", { method: "POST" });
      }
    } catch {
      // ignore network errors on logout
    }
    setStoredToken(null);
    setToken(null);
    setUser(null);
    await signOut(firebaseAuth).catch(() => undefined);
    queryClient.clear();
  };

  const applyPreferences = useCallback(
    (prefs: UserPreference) => {
      if (prefs.theme === "dark" || prefs.theme === "light") {
        setTheme(prefs.theme);
      }
      setUser((prev) => (prev ? { ...prev, preferences: prefs } : prev));
    },
    [setTheme]
  );

  const updatePreferences = async (patch: Partial<UserPreference>): Promise<UserPreference> => {
    const updated = await apiFetch<UserPreference>("/api/auth/preferences", {
      method: "PATCH",
      body: JSON.stringify(patch),
    });
    applyPreferences(updated);
    return updated;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        login,
        register,
        signInWithGooglePopup,
        startGoogleRedirect,
        completeGoogleRedirect,
        logout,
        refreshUser,
        updatePreferences,
        applyPreferences,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
