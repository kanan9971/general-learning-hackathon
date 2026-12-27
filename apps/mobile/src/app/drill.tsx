import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';

import {
  finishDrill,
  getDrillSummary,
  startDrill,
  type Drill,
  type DrillMode,
  type DrillResult,
  type DrillSummary,
  type DrillTopicScore,
} from '@/api/client';
import { Card } from '@/components/Card';
import { Chip, ChipRow } from '@/components/Chip';
import { HeroCard } from '@/components/HeroCard';
import { applyKey, Keypad, parseEntry } from '@/components/Keypad';
import { PrimaryButton } from '@/components/PrimaryButton';
import { ProgressBar } from '@/components/ProgressBar';
import { Screen } from '@/components/Screen';
import { SectionHeader } from '@/components/SectionHeader';
import { SegmentedTabs } from '@/components/SegmentedTabs';
import { SelectableChip } from '@/components/SelectableChip';
import { ThemedText } from '@/components/themed-text';
import { Fonts, OnDark, Palette } from '@/constants/theme';
import { getPlan } from '@/lib/learner';

const ABOUT: Record<DrillMode, string> = {
  sprint: 'Two minutes of desk maths: bond maths, FX, options and probability. Approximations within 2% count.',
  test: '80 arithmetic questions in 8 minutes, like a trading-firm screen. Answers must be exact.',
};
const message = (e: unknown) => (e instanceof Error ? e.message : 'Something went wrong');

export default function DrillScreen() {
  const params = useLocalSearchParams<{ mode?: DrillMode }>();
  const [mode, setMode] = useState<DrillMode>(params.mode === 'test' ? 'test' : 'sprint');
  const [picked, setPicked] = useState<string[]>([]);
  const [summary, setSummary] = useState<DrillSummary | null>(null);
  const [drill, setDrill] = useState<Drill | null>(null);
  const [result, setResult] = useState<DrillResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (drill) return;
    getDrillSummary()
      .then(setSummary)
      .catch((e) => setError(message(e)));
  }, [drill]);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const plan = await getPlan();
      const next = await startDrill({ mode, level: plan?.level, topics: mode === 'sprint' ? picked : [] });
      setResult(null);
      setDrill(next);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  };

  if (drill && !result) return <Running key={drill.drill_id} drill={drill} onResult={setResult} onQuit={() => setDrill(null)} />;
  if (result) {
    return (
      <Results
        result={result}
        busy={busy}
        error={error}
        onAgain={() => void start()}
        onDone={() => {
          setResult(null);
          setDrill(null);
        }}
      />
    );
  }

  const best = summary?.best[mode];
  return (
    <Screen
      title="Maths drill"
      subtitle="Quick maths under a clock, as in a trading interview"
      safeEdges={['bottom']}
      footer={<PrimaryButton label={mode === 'sprint' ? 'Start the 2-minute sprint' : 'Start the 8-minute test'} icon="timer-outline" loading={busy} disabled={busy} onPress={() => void start()} />}
    >
      <Stack.Screen options={{ title: 'Maths drill' }} />
      <SegmentedTabs
        tabs={[
          { id: 'sprint' as DrillMode, label: '2-minute sprint' },
          { id: 'test' as DrillMode, label: '80 in 8' },
        ]}
        value={mode}
        onChange={setMode}
      />
      <Card>
        <ThemedText type="small">{ABOUT[mode]}</ThemedText>
        <ThemedText type="smallBold">{best == null ? 'No score yet' : `Your best: ${best} correct`}</ThemedText>
      </Card>
      {error ? <ErrorText text={error} /> : null}
      {!summary && !error ? <ActivityIndicator color={Palette.primary} /> : null}
      {mode === 'sprint' && summary ? (
        <>
          <SectionHeader title="Topics" meta={picked.length ? `${picked.length} chosen` : 'all desk topics'} />
          <ChipRow>
            {summary.topics.map((t) => (
              <SelectableChip
                key={t.id}
                label={t.title}
                selected={picked.includes(t.id)}
                onPress={() => setPicked((p) => (p.includes(t.id) ? p.filter((x) => x !== t.id) : [...p, t.id]))}
              />
            ))}
          </ChipRow>
        </>
      ) : null}
      {summary?.by_topic.length ? (
        <>
          <SectionHeader title="Accuracy by topic" meta="weakest first" />
          <TopicBars scores={summary.by_topic} />
        </>
      ) : null}
    </Screen>
  );
}

function ErrorText({ text }: { text: string }) {
  return (
    <ThemedText type="small" style={{ color: Palette.error }} accessibilityRole="alert">
      {text}
    </ThemedText>
  );
}

function TopicBars({ scores }: { scores: DrillTopicScore[] }) {
  return (
    <Card style={{ gap: 12 }}>
      {scores.map((t) => (
        <View key={t.topic} style={{ gap: 4 }}>
          <View style={styles.between}>
            <ThemedText type="small">{t.title}</ThemedText>
            <ThemedText type="smallBold">
              {t.correct}/{t.seen}
            </ThemedText>
          </View>
          <ProgressBar percent={Math.round((t.correct / t.seen) * 100)} />
        </View>
      ))}
    </Card>
  );
}

// ---- The clock is running ----
function Running({ drill, onResult, onQuit }: { drill: Drill; onResult: (r: DrillResult) => void; onQuit: () => void }) {
  const [deadline] = useState(() => Date.now() + drill.seconds * 1000);
  const [left, setLeft] = useState(drill.seconds);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [entry, setEntry] = useState('');
  const [error, setError] = useState<string | null>(null);

  const q = drill.questions[answers.length];
  const over = left <= 0 || !q;

  useEffect(() => {
    const t = setInterval(() => setLeft(Math.max(0, Math.ceil((deadline - Date.now()) / 1000))), 200);
    return () => clearInterval(t);
  }, [deadline]);

  const submit = useCallback(() => {
    finishDrill({ drill_id: drill.drill_id, answers })
      .then(onResult)
      .catch((e) => setError(message(e)));
  }, [drill.drill_id, answers, onResult]);

  useEffect(() => {
    if (over) submit();
  }, [over, submit]);

  const answer = (value: number | null) => {
    if (over) return;
    setAnswers((a) => [...a, value]);
    setEntry('');
  };
  const typed = parseEntry(entry);

  if (over) {
    return (
      <Screen safeEdges={['bottom']}>
        <Stack.Screen options={{ title: 'Time' }} />
        {error ? (
          <Card tone="error">
            <ThemedText type="smallBold">Couldn&apos;t mark your drill</ThemedText>
            <ThemedText type="small">{error}. Your answers are still here.</ThemedText>
            <PrimaryButton
              label="Try again"
              onPress={() => {
                setError(null);
                submit();
              }}
            />
            <PrimaryButton label="Leave" variant="ghost" onPress={onQuit} />
          </Card>
        ) : (
          <ActivityIndicator color={Palette.primary} />
        )}
      </Screen>
    );
  }

  return (
    <Screen
      safeEdges={['bottom']}
      footer={<Keypad onKey={(k) => setEntry((v) => applyKey(v, k))} onEnter={() => (typed === null ? undefined : answer(typed))} canEnter={typed !== null} />}
    >
      <Stack.Screen options={{ title: drill.mode === 'test' ? '80 in 8' : 'Sprint' }} />
      <View style={styles.between}>
        <Text style={[styles.clock, left <= 10 && { color: Palette.error }]} accessibilityLabel={`${left} seconds left`}>
          {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}
        </Text>
        <ThemedText type="small" themeColor="textSecondary">
          Question {answers.length + 1}
          {drill.mode === 'test' ? ` of ${drill.questions.length}` : ''}
        </ThemedText>
      </View>
      <ProgressBar percent={(left / drill.seconds) * 100} color={left <= 10 ? Palette.error : Palette.primary} />
      <Text style={drill.mode === 'test' ? styles.sum : styles.prompt}>{q.prompt}</Text>
      <View style={styles.entry}>
        <Text style={[styles.value, !entry && { color: Palette.subtle }]} accessibilityLabel={`Your answer: ${entry || 'empty'}`}>
          {entry || '?'}
        </Text>
        {q.unit ? (
          <ThemedText type="small" themeColor="textSecondary">
            {q.unit}
          </ThemedText>
        ) : null}
      </View>
      <PrimaryButton label="Skip" variant="ghost" onPress={() => answer(null)} />
    </Screen>
  );
}

// ---- Marked, with worked solutions ----
function Results({ result: r, busy, error, onAgain, onDone }: { result: DrillResult; busy: boolean; error: string | null; onAgain: () => void; onDone: () => void }) {
  const router = useRouter();
  const missed = r.items.filter((i) => i.verdict !== 'correct');
  const accuracy = r.answered ? Math.round((r.correct / r.answered) * 100) : 0;
  const fmt = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 3 }).replace('-', '−');
  return (
    <Screen
      safeEdges={['bottom']}
      footer={
        <>
          <PrimaryButton label="Go again" icon="refresh" loading={busy} disabled={busy} onPress={onAgain} />
          <PrimaryButton label="Change drill" variant="ghost" onPress={onDone} />
        </>
      }
    >
      <Stack.Screen options={{ title: 'Your result' }} />
      <HeroCard tone={r.is_best ? 'success' : 'primary'}>
        <ThemedText type="kicker" style={{ color: OnDark.accent }}>
          {r.is_best ? 'New best' : r.mode === 'test' ? '80 in 8' : 'Sprint'}
        </ThemedText>
        <ThemedText type="display" style={{ color: OnDark.fg }}>
          {r.correct} correct
        </ThemedText>
        <ThemedText type="small" style={{ color: OnDark.muted }}>
          {r.answered} answered · {accuracy}% accurate
          {r.correct ? ` · ${(r.seconds / r.correct).toFixed(1)}s per correct answer` : ''}
        </ThemedText>
      </HeroCard>
      {error ? <ErrorText text={error} /> : null}
      {!r.counted && r.seen ? (
        <Card tone="accent">
          <ThemedText type="small">Not saved as a new score: it arrived late, or was already handed in.</ThemedText>
        </Card>
      ) : null}
      {r.by_topic.length > 1 ? (
        <>
          <SectionHeader title="By topic" />
          <TopicBars scores={r.by_topic} />
        </>
      ) : null}
      {missed.length ? (
        <>
          <SectionHeader title="Worked solutions" meta={`${missed.length} missed`} />
          {missed.map((i) => (
            <Card key={i.prompt} style={{ gap: 6 }}>
              <ThemedText type="smallBold">{i.prompt}</ThemedText>
              <ChipRow>
                <Chip label={i.given === null ? 'Skipped' : `You: ${fmt(i.given)}`} tone={i.given === null ? 'neutral' : 'error'} size="sm" />
                <Chip label={`Answer: ${fmt(i.answer)}`} tone="success" size="sm" />
              </ChipRow>
              <ThemedText type="small" themeColor="textSecondary">
                {i.solution}
              </ThemedText>
            </Card>
          ))}
        </>
      ) : null}
      <PrimaryButton label="Back to Practice" variant="ghost" onPress={() => router.replace('/(tabs)/practice')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  between: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  clock: { fontFamily: Fonts.mono, fontSize: 28, color: Palette.text, fontVariant: ['tabular-nums'] },
  prompt: { color: Palette.text, fontSize: 20, lineHeight: 28, fontWeight: '600', minHeight: 112 },
  sum: { color: Palette.text, fontSize: 36, lineHeight: 44, fontWeight: '700', minHeight: 72, textAlign: 'center' },
  entry: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'center', gap: 8, borderBottomWidth: 2, borderBottomColor: Palette.primary, paddingBottom: 6 },
  value: { fontSize: 34, fontWeight: '700', color: Palette.text, fontVariant: ['tabular-nums'] },
});
