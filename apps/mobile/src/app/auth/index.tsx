import { useState } from 'react';

import { Card } from '@/components/Card';
import { Disclaimer } from '@/components/Disclaimer';
import { FormField } from '@/components/FormField';
import { PrimaryButton } from '@/components/PrimaryButton';
import { Screen } from '@/components/Screen';
import { ThemedText } from '@/components/themed-text';
import { Palette } from '@/constants/theme';
import { resendConfirmation, sendPasswordReset, signIn, signUp } from '@/lib/auth';

type Mode = 'sign-in' | 'sign-up' | 'forgot' | 'confirm-sent' | 'reset-sent';
const MIN_PASSWORD = 8;

const COPY: Record<Mode, { title: string; subtitle: string; cta: string }> = {
  'sign-in': { title: 'Sign in', subtitle: 'Your progress follows you on every device.', cta: 'Sign in' },
  'sign-up': { title: 'Create your account', subtitle: 'Free while we are in beta.', cta: 'Create account' },
  forgot: { title: 'Reset your password', subtitle: 'We will email you a link to set a new one.', cta: 'Send reset link' },
  'confirm-sent': { title: 'Check your email', subtitle: 'Open the link we sent to confirm your address, then sign in.', cta: 'Back to sign in' },
  'reset-sent': { title: 'Check your email', subtitle: 'If that address has an account, a reset link is on its way.', cta: 'Back to sign in' },
};

export default function AuthScreen() {
  const [mode, setMode] = useState<Mode>('sign-in');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const go = (m: Mode) => {
    setMode(m);
    setError(null);
    setNotice(null);
  };
  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  const address = email.trim();
  const sent = mode === 'confirm-sent' || mode === 'reset-sent';
  const needsPassword = mode === 'sign-in' || mode === 'sign-up';
  const valid =
    sent || (/^\S+@\S+\.\S+$/.test(address) && (!needsPassword || password.length >= (mode === 'sign-up' ? MIN_PASSWORD : 1)));

  const submit = () =>
    void run(async () => {
      if (sent) return go('sign-in');
      if (mode === 'sign-in') return signIn(address, password); // the root layout takes over from here
      if (mode === 'sign-up') {
        await signUp(address, password);
        return go('confirm-sent');
      }
      await sendPasswordReset(address);
      go('reset-sent');
    });

  const copy = COPY[mode];
  return (
    <Screen
      title={copy.title}
      subtitle={copy.subtitle}
      safeEdges={['top', 'bottom']}
      footer={
        <>
          <PrimaryButton label={copy.cta} loading={busy} disabled={!valid || busy} onPress={submit} />
          <Disclaimer />
        </>
      }
    >
      {sent ? (
        <Card tone="info">
          <ThemedText type="small">Sent to {address}. It can take a minute, and may land in spam.</ThemedText>
          {mode === 'confirm-sent' ? (
            <PrimaryButton
              label="Send it again"
              variant="ghost"
              disabled={busy}
              onPress={() =>
                void run(async () => {
                  await resendConfirmation(address);
                  setNotice('Sent again.');
                })
              }
            />
          ) : null}
        </Card>
      ) : (
        <Card style={{ gap: 16 }}>
          <FormField
            label="Email"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="email"
            keyboardType="email-address"
            inputMode="email"
          />
          {needsPassword ? (
            <FormField
              label="Password"
              hint={mode === 'sign-up' ? `At least ${MIN_PASSWORD} characters` : undefined}
              value={password}
              onChangeText={setPassword}
              secureTextEntry
              autoCapitalize="none"
              autoComplete={mode === 'sign-up' ? 'new-password' : 'current-password'}
              onSubmitEditing={() => (valid && !busy ? submit() : undefined)}
            />
          ) : null}
        </Card>
      )}

      {error ? (
        <ThemedText type="small" style={{ color: Palette.error }} accessibilityRole="alert">
          {error}
        </ThemedText>
      ) : null}
      {notice ? <ThemedText type="small">{notice}</ThemedText> : null}

      {mode === 'sign-in' ? (
        <>
          <PrimaryButton label="New here? Create an account" variant="secondary" onPress={() => go('sign-up')} />
          <PrimaryButton label="Forgot your password?" variant="ghost" onPress={() => go('forgot')} />
        </>
      ) : !sent ? (
        <PrimaryButton label="Back to sign in" variant="ghost" onPress={() => go('sign-in')} />
      ) : null}
    </Screen>
  );
}
