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

type Auth = {
  user: User | null;
  loading: boolean;
  error: string;
  aiService: string;
  aiEnabled: boolean | null;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
};
const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [aiService, setAIService] = useState("dịch vụ AI");
  const [aiEnabled, setAIEnabled] = useState<boolean | null>(null);
  const refresh = useCallback(async () => {
    setUser(await api<User>("/me"));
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
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    api<User>("/me")
      .then((next) => {
        if (alive) setUser(next);
      })
      .catch((reason) => {
        if (alive && !(reason instanceof ApiError && reason.status === 401)) setError(reason.message);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [sessionUserId]);
  async function logout() {
    const client = await authClient();
    const response = await client?.auth.signOut();
    if (response?.error) throw response.error;
    setUser(null);
    window.location.hash = "#/";
  }
  return (
    <Context.Provider value={{ user, loading, error, aiService, aiEnabled, refresh, logout }}>
      {children}
    </Context.Provider>
  );
}

export function useAuth() {
  const context = useContext(Context);
  if (!context) throw new Error("AuthProvider missing");
  return context;
}
