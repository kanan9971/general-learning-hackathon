import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';
import { Stack, useRouter, useSegments } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useFonts } from 'expo-font';
import { Fraunces_600SemiBold, Fraunces_700Bold } from '@expo-google-fonts/fraunces';
import { JetBrainsMono_500Medium } from '@expo-google-fonts/jetbrains-mono';

import { Card } from '@/components/Card';
import { PrimaryButton } from '@/components/PrimaryButton';
import { ThemedText } from '@/components/themed-text';
import { authConfigured, signOut, watchSession } from '@/lib/auth';
import { clearLearner, isOnboarded, syncFromAccount } from '@/lib/learner';
import { Fonts, Palette } from '@/constants/theme';

export default function RootLayout() {
  // undefined = still checking, null = signed out, string = signed-in user id
  const [userId, setUserId] = useState<string | null | undefined>(undefined);
  const [recovery, setRecovery] = useState(false);
  const [syncedFor, setSyncedFor] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [onboarded, setOnboarded] = useState(false);
  const [fontsLoaded, fontError] = useFonts({
    Fraunces_600SemiBold,
    Fraunces_700Bold,
    JetBrainsMono_500Medium,
  });
  const segments = useSegments();
  const router = useRouter();

  const signedOut = authConfigured && userId === null;
  const ready = signedOut || (userId !== undefined && syncedFor === (userId ?? 'local'));

  useEffect(
    () =>
      watchSession((session, isRecovery) => {
        setUserId(session?.user.id ?? null);
        if (isRecovery) setRecovery(true);
      }),
    [],
  );

  // Load the account onto this device once per sign-in; forget it on sign-out.
  useEffect(() => {
    if (userId === undefined) return;
    let live = true;
    (async () => {
      if (signedOut) {
        await clearLearner();
        if (live) {
          setSyncedFor(null);
          setOnboarded(false);
        }
        return;
      }
      try {
        if (userId) await syncFromAccount();
        const v = await isOnboarded();
        if (!live) return;
        setOnboarded(v);
        setSyncError(null);
        setSyncedFor(userId ?? 'local');
      } catch (e) {
        if (live) setSyncError(e instanceof Error ? e.message : 'Could not load your account');
      }
    })();
    return () => {
      live = false;
    };
  }, [userId, signedOut, attempt]);

  useEffect(() => {
    if (!ready || signedOut) return;
    isOnboarded().then(setOnboarded);
  }, [ready, signedOut, segments]);

  useEffect(() => {
    if (!ready) return;
    const segs = segments as string[];
    const inAuth = segs[0] === 'auth';
    if (signedOut) {
      if (!inAuth) router.replace('/auth');
      return;
    }
    if (recovery) {
      if (!(inAuth && segs[1] === 'reset')) router.replace('/auth/reset');
      else setRecovery(false);
      return;
    }
    if (inAuth && segs[1] === 'reset') return;
    const inOnboarding = segs[0] === 'onboarding';
    if (!onboarded && !inOnboarding) {
      router.replace('/onboarding');
    } else if (onboarded && (inAuth || (inOnboarding && (!segs[1] || segs[1] === 'index')))) {
      router.replace('/(tabs)');
    }
  }, [ready, signedOut, recovery, onboarded, segments, router]);

  if (syncError && !ready) {
    return (
      <View style={{ flex: 1, justifyContent: 'center', padding: 24, backgroundColor: Palette.pageBackground }}>
        <Card tone="error">
          <ThemedText type="smallBold">Couldn&apos;t load your account</ThemedText>
          <ThemedText type="small" themeColor="textSecondary">
            {syncError}
          </ThemedText>
          <PrimaryButton
            label="Try again"
            onPress={() => {
              setSyncError(null);
              setAttempt((n) => n + 1);
            }}
          />
          <PrimaryButton label="Sign out" variant="ghost" onPress={() => void signOut()} />
        </Card>
      </View>
    );
  }

  if (!ready || (!fontsLoaded && !fontError)) {
    return (
      <View
        style={{
          flex: 1,
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: Palette.pageBackground,
        }}
      >
        <ActivityIndicator color={Palette.primary} />
      </View>
    );
  }

  return (
    <>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: Palette.pageBackground },
          headerStyle: { backgroundColor: Palette.pageBackground },
          headerShadowVisible: false,
          headerTintColor: Palette.primary,
          headerTitleStyle: { color: Palette.text, fontFamily: Fonts.displaySemi, fontWeight: '600', fontSize: 17 },
          headerBackButtonDisplayMode: 'minimal',
        }}
      >
        <Stack.Screen name="auth/index" />
        <Stack.Screen name="auth/reset" />
        <Stack.Screen name="onboarding" />
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="event/[id]" options={{ headerShown: true, title: 'Case study' }} />
        <Stack.Screen name="topics" options={{ headerShown: true, title: 'Topics' }} />
        <Stack.Screen name="market/[section]" options={{ headerShown: true, title: 'Market' }} />
        <Stack.Screen name="interests" options={{ headerShown: true, title: 'Interests' }} />
        <Stack.Screen name="drill" options={{ headerShown: true, title: 'Maths drill' }} />
        <Stack.Screen name="pitch" options={{ headerShown: true, title: 'Pitch a trade' }} />
        <Stack.Screen name="lab" options={{ headerShown: true, title: 'Market Lab' }} />
        <Stack.Screen name="daily/[task]" options={{ headerShown: true, title: 'Session' }} />
        <Stack.Screen name="profile" options={{ headerShown: true, title: 'Profile' }} />
        <Stack.Screen name="paper" />
        <Stack.Screen name="progress" options={{ headerShown: true, title: 'Progress' }} />
        <Stack.Screen name="placement" options={{ headerShown: true, title: 'Placement' }} />
        <Stack.Screen name="quiz-setup" options={{ headerShown: true, title: 'Endless quiz' }} />
        <Stack.Screen name="connect" options={{ headerShown: true, title: 'How it connects' }} />
        <Stack.Screen name="overview" options={{ headerShown: true, title: 'AI overview' }} />
        <Stack.Screen name="quiz" options={{ headerShown: true, title: 'Quiz' }} />
        <Stack.Screen name="feedback" options={{ headerShown: true, title: 'Feedback' }} />
        <Stack.Screen name="lesson" options={{ headerShown: true, title: 'Lesson' }} />
      </Stack>
    </>
  );
}
