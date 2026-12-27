import AsyncStorage from '@react-native-async-storage/async-storage';
import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js';
import Constants from 'expo-constants';
import { Platform } from 'react-native';

const SUPABASE_URL =
  process.env.EXPO_PUBLIC_SUPABASE_URL ??
  (Constants.expoConfig?.extra?.supabaseUrl as string | undefined) ??
  '';

const SUPABASE_ANON_KEY =
  process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY ??
  (Constants.expoConfig?.extra?.supabaseAnonKey as string | undefined) ??
  '';

/** Where the links in confirmation and reset emails open. Must be on Supabase's redirect allow-list. */
const WEB_URL = process.env.EXPO_PUBLIC_WEB_URL ?? 'https://deskready-app.vercel.app';

/** False only in local development without a key: the backend's dev bypass then stands in for a login. */
export const authConfigured = !!SUPABASE_URL && !!SUPABASE_ANON_KEY;

let client: SupabaseClient | null = null;

function getClient(): SupabaseClient | null {
  if (!authConfigured) return null;
  if (!client) {
    client = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: {
        storage: AsyncStorage,
        autoRefreshToken: true,
        persistSession: true,
        // Email links land on the web app with the session in the URL.
        detectSessionInUrl: Platform.OS === 'web',
      },
    });
  }
  return client;
}

function requireClient(): SupabaseClient {
  const sb = getClient();
  if (!sb) throw new Error('Sign-in is not set up in this build.');
  return sb;
}

function redirect(path: string): string {
  const base = Platform.OS === 'web' && typeof window !== 'undefined' ? window.location.origin : WEB_URL;
  return `${base}${path}`;
}

/** Calls back with the current session and on every change. `recovery` = opened from a password-reset email. */
export function watchSession(cb: (session: Session | null, recovery: boolean) => void): () => void {
  const sb = getClient();
  if (!sb) {
    cb(null, false);
    return () => undefined;
  }
  const { data } = sb.auth.onAuthStateChange((event, session) => cb(session, event === 'PASSWORD_RECOVERY'));
  return () => data.subscription.unsubscribe();
}

export async function signIn(email: string, password: string): Promise<void> {
  const { error } = await requireClient().auth.signInWithPassword({ email, password });
  if (error) throw error;
}

/** Supabase answers the same way for an address that already has an account, so neither do we reveal it. */
export async function signUp(email: string, password: string): Promise<void> {
  const { error } = await requireClient().auth.signUp({ email, password, options: { emailRedirectTo: redirect('/') } });
  if (error) throw error;
}

export async function resendConfirmation(email: string): Promise<void> {
  const { error } = await requireClient().auth.resend({ type: 'signup', email, options: { emailRedirectTo: redirect('/') } });
  if (error) throw error;
}

export async function sendPasswordReset(email: string): Promise<void> {
  const { error } = await requireClient().auth.resetPasswordForEmail(email, { redirectTo: redirect('/auth/reset') });
  if (error) throw error;
}

export async function setPassword(password: string): Promise<void> {
  const { error } = await requireClient().auth.updateUser({ password });
  if (error) throw error;
}

export async function signOut(): Promise<void> {
  // Local scope works offline and leaves the learner's other devices signed in.
  await getClient()?.auth.signOut({ scope: 'local' });
}

/** Always ask the client: it refreshes the token when it is about to expire (they last about an hour). */
export async function getAccessToken(): Promise<string | undefined> {
  const { data } = (await getClient()?.auth.getSession()) ?? { data: { session: null } };
  return data.session?.access_token;
}
