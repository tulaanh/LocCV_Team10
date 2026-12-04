import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import type { Session } from "@supabase/supabase-js";
import { api, ApiError, authClient, publicConfig } from "./lib/api";
import type { User } from "./types";

export type HeaderUser = Pick<User, "id" | "role" | "name" | "email">;
const HEADER_HINT_KEY = "loccv_header_hint";

function toHeaderUser(user: User): HeaderUser {
  return { id: user.id, role: user.role, name: user.name, email: user.email };
}

function readHeaderHint(): HeaderUser | null {
  try {
    const raw = window.sessionStorage.getItem(HEADER_HINT_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<HeaderUser>;
    if (
      typeof parsed?.id === "string" &&
      (parsed.role === "candidate" || parsed.role === "recruiter") &&
      typeof parsed.name === "string" &&
      typeof parsed.email === "string"
    ) {
      return { id: parsed.id, role: parsed.role, name: parsed.name, email: parsed.email };
    }
    return null;
  } catch {
    return null;
  }
}

function writeHeaderHint(value: HeaderUser | null) {
  try {
    if (!value) window.sessionStorage.removeItem(HEADER_HINT_KEY);
    else window.sessionStorage.setItem(HEADER_HINT_KEY, JSON.stringify(value));
  } catch {
    // Ignore storage errors in restricted browser contexts.
  }
}

type Auth = {
  user: User | null;
  headerUser: HeaderUser | null;
  loading: boolean;
  error: string;
  aiService: string;
  aiEnabled: boolean | null;
  recommendationsEnabled: boolean;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
};
const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [user, setUser] = useState<User | null>(null);
  const [headerHint, setHeaderHint] = useState<HeaderUser | null>(() => readHeaderHint());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [aiService, setAIService] = useState("dịch vụ AI");
  const [aiEnabled, setAIEnabled] = useState<boolean | null>(null);
  const [recommendationsEnabled, setRecommendationsEnabled] = useState(false);
  const refresh = useCallback(async () => {
    const next = await api<User>("/me");
    const hint = toHeaderUser(next);
    writeHeaderHint(hint);
    setHeaderHint(hint);
    setUser(next);
  }, []);
  useEffect(() => {
    let alive = true;
    let unsubscribe = () => {};
    authClient()
      .then(async (client) => {
        const config = await publicConfig();
        if (!alive) return;
        setAIService(config.aiService || "dịch vụ AI");
        setAIEnabled(config.aiEnabled === true);
        setRecommendationsEnabled(config.recommendationsEnabled === true);
        if (config.localMode) {
          try {
            const localUser = await api<User>("/me");
            if (alive) setSession({ user: { id: localUser.id } } as Session);
          } catch {
            if (alive) setSession(null);
          }
          return;
        }
        if (!client) {
          setSession(null);
          return;
        }
        const { data: subscription } = client.auth.onAuthStateChange(
          (_event, next) => {
            if (alive) setSession(next);
          },
        );
        unsubscribe = () => subscription.subscription.unsubscribe();
        const { data, error: sessionError } = await client.auth.getSession();
        if (sessionError) throw sessionError;
        if (alive) setSession(data.session);
      })
      .catch((reason) => {
        if (alive) {
          setError(reason.message);
          setSession(null);
        }
      });
    return () => {
      alive = false;
      unsubscribe();
    };
  }, []);
  const sessionUserId = session === undefined ? undefined : session?.user.id ?? null;
  useEffect(() => {
    if (sessionUserId === undefined) return;
    let alive = true;
    setUser(null);
    if (!sessionUserId) {
      writeHeaderHint(null);
      setHeaderHint(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    api<User>("/me")
      .then((next) => {
        if (alive) {
          const hint = toHeaderUser(next);
          writeHeaderHint(hint);
          setHeaderHint(hint);
          setUser(next);
        }
      })
      .catch((reason) => {
        if (alive && reason instanceof ApiError && reason.status === 401) {
          writeHeaderHint(null);
          setHeaderHint(null);
        } else if (alive) {
          setError(reason.message);
        }
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [sessionUserId]);
  async function logout() {
    const config = await publicConfig();
    if (config.localMode) await api("/local-auth/logout", { method: "POST" });
    else {
      const client = await authClient();
      const response = await client?.auth.signOut();
      if (response?.error) throw response.error;
    }
    writeHeaderHint(null);
    setHeaderHint(null);
    setUser(null);
    window.location.hash = "#/";
  }
  const headerUser = user ? toHeaderUser(user) : loading ? headerHint : null;
  return (
    <Context.Provider value={{ user, headerUser, loading, error, aiService, aiEnabled, recommendationsEnabled, refresh, logout }}>
      {children}
    </Context.Provider>
  );
}

export function useAuth() {
  const context = useContext(Context);
  if (!context) throw new Error("AuthProvider missing");
  return context;
}
