import { useState } from 'react';
import { useRouter } from 'expo-router';

import { Card } from '@/components/Card';
import { FormField } from '@/components/FormField';
import { PrimaryButton } from '@/components/PrimaryButton';
import { Screen } from '@/components/Screen';
import { ThemedText } from '@/components/themed-text';
import { Palette } from '@/constants/theme';
import { setPassword } from '@/lib/auth';

const MIN_PASSWORD = 8;

/** Opened from the reset email, already signed in by the link. */
export default function ResetPasswordScreen() {
  const router = useRouter();
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await setPassword(value);
      router.replace('/(tabs)');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save the new password');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen
      title="Set a new password"
      safeEdges={['top', 'bottom']}
      footer={<PrimaryButton label="Save password" loading={busy} disabled={busy || value.length < MIN_PASSWORD} onPress={() => void save()} />}
    >
      <Card>
        <FormField
          label="New password"
          hint={`At least ${MIN_PASSWORD} characters`}
          value={value}
          onChangeText={setValue}
          secureTextEntry
          autoCapitalize="none"
          autoComplete="new-password"
        />
        {error ? (
          <ThemedText type="small" style={{ color: Palette.error }} accessibilityRole="alert">
            {error}
          </ThemedText>
        ) : null}
      </Card>
    </Screen>
  );
}
