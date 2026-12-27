import { useEffect, useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import { PrimaryButton } from '@/components/PrimaryButton';
import { ProgressBar } from '@/components/ProgressBar';
import { ThemedText } from '@/components/themed-text';
import { Fonts, Palette, Radius } from '@/constants/theme';

/**
 * A text box on a clock. It locks at zero and keeps what was written. Plain multiline input, so the
 * keyboard's own dictation works and no audio ever reaches us. Remount (change `key`) to restart it.
 */
export function TimedAnswer({
  seconds,
  minChars,
  placeholder,
  cta,
  busy,
  onSubmit,
  onRestart,
}: {
  seconds: number;
  minChars: number;
  placeholder: string;
  cta: string;
  busy: boolean;
  onSubmit: (text: string) => void;
  /** Offered when time runs out before there is enough to send. */
  onRestart?: () => void;
}) {
  const [deadline] = useState(() => Date.now() + seconds * 1000);
  const [left, setLeft] = useState(seconds);
  const [text, setText] = useState('');
  useEffect(() => {
    const t = setInterval(() => setLeft(Math.max(0, Math.ceil((deadline - Date.now()) / 1000))), 250);
    return () => clearInterval(t);
  }, [deadline]);

  const over = left === 0;
  const enough = text.trim().length >= minChars;
  return (
    <View style={{ gap: 12 }}>
      <View style={styles.row}>
        <Text style={[styles.clock, left <= 10 && { color: Palette.error }]} accessibilityLabel={`${left} seconds left`}>
          {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')}
        </Text>
        <ThemedText type="caption" themeColor="textSecondary">
          {over ? 'Time. Send what you have.' : "Type, or use your keyboard's microphone"}
        </ThemedText>
      </View>
      <ProgressBar percent={(left / seconds) * 100} color={left <= 10 ? Palette.error : Palette.primary} />
      <TextInput
        accessibilityLabel={placeholder}
        value={text}
        onChangeText={setText}
        editable={!over && !busy}
        multiline
        autoFocus
        placeholder={placeholder}
        placeholderTextColor={Palette.muted}
        style={[styles.input, over && { backgroundColor: Palette.surfaceSunken }]}
      />
      {over && !enough && onRestart ? (
        <PrimaryButton label="Not enough to send. Start the clock again" variant="secondary" onPress={onRestart} />
      ) : (
        <PrimaryButton
          label={cta}
          loading={busy}
          disabled={busy || (!enough && !over)}
          onPress={() => onSubmit(enough ? text.trim() : '(No answer given in time.)')}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  clock: { fontFamily: Fonts.mono, fontSize: 28, color: Palette.text, fontVariant: ['tabular-nums'] },
  input: {
    minHeight: 150,
    borderWidth: 1,
    borderColor: Palette.border,
    borderRadius: Radius.sm,
    padding: 12,
    fontSize: 16,
    lineHeight: 23,
    color: Palette.text,
    backgroundColor: Palette.surface,
    textAlignVertical: 'top',
  },
});
