import React, { useEffect, useState } from 'react';

export interface NumericInputProps
  extends Omit<
    React.InputHTMLAttributes<HTMLInputElement>,
    'value' | 'onChange' | 'type' | 'min' | 'max'
  > {
  value: number | '' | null | undefined;
  onValueChange: (val: number | null) => void;
  allowDecimal?: boolean;
  min?: number;
  max?: number;
  fallbackOnBlur?: number;
}

function formatExternal(v: number | '' | null | undefined): string {
  if (v === null || v === undefined || v === '' || Number.isNaN(v)) return '';
  return String(v);
}

function sanitizeNumericText(input: string, allowDecimal: boolean, allowNegative: boolean): string {
  // Turkish keyboard comma -> dot
  let s = input.replace(/,/g, '.');

  let out = '';
  let seenDot = false;
  let seenMinus = false;

  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (ch >= '0' && ch <= '9') {
      out += ch;
    } else if (ch === '.' && allowDecimal && !seenDot) {
      seenDot = true;
      out += out === '' || out === '-' ? '0.' : '.';
    } else if (ch === '-' && allowNegative && i === 0 && !seenMinus) {
      seenMinus = true;
      out += '-';
    }
  }

  // Strip unnecessary leading zeros like "070" -> "70", while preserving "0" and "0.5"
  out = out.replace(/^(-?)0+(\d)/, '$1$2');
  return out;
}

export const NumericInput: React.FC<NumericInputProps> = ({
  value,
  onValueChange,
  allowDecimal = false,
  min,
  max,
  fallbackOnBlur,
  onFocus,
  onBlur,
  ...rest
}) => {
  const [focused, setFocused] = useState(false);
  const [raw, setRaw] = useState<string>(() => formatExternal(value));

  // Sync external value updates ONLY when not actively editing
  useEffect(() => {
    if (!focused) {
      setRaw(formatExternal(value));
    }
  }, [value, focused]);

  const allowNegative = min !== undefined && min < 0;

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const cleaned = sanitizeNumericText(e.target.value, allowDecimal, allowNegative);
    setRaw(cleaned);

    if (cleaned === '' || cleaned === '-' || cleaned === '.' || cleaned === '-.') {
      onValueChange(null);
      return;
    }

    const parsed = Number(cleaned);
    if (Number.isFinite(parsed)) {
      onValueChange(parsed);
    }
  };

  const handleFocus = (e: React.FocusEvent<HTMLInputElement>) => {
    setFocused(true);
    onFocus?.(e);
  };

  const handleBlur = (e: React.FocusEvent<HTMLInputElement>) => {
    setFocused(false);
    const trimmed = raw.trim();
    if (trimmed === '' || trimmed === '-' || trimmed === '.' || trimmed === '-.') {
      if (fallbackOnBlur !== undefined) {
        setRaw(String(fallbackOnBlur));
        onValueChange(fallbackOnBlur);
      } else {
        setRaw('');
        onValueChange(null);
      }
      onBlur?.(e);
      return;
    }

    let parsed = Number(trimmed);
    if (!Number.isFinite(parsed)) {
      if (fallbackOnBlur !== undefined) {
        setRaw(String(fallbackOnBlur));
        onValueChange(fallbackOnBlur);
      } else {
        setRaw('');
        onValueChange(null);
      }
      onBlur?.(e);
      return;
    }

    if (min !== undefined && parsed < min) parsed = min;
    if (max !== undefined && parsed > max) parsed = max;

    setRaw(String(parsed));
    onValueChange(parsed);
    onBlur?.(e);
  };

  return (
    <input
      {...rest}
      type="text"
      inputMode={allowDecimal ? 'decimal' : 'numeric'}
      autoComplete="off"
      value={raw}
      onChange={handleChange}
      onFocus={handleFocus}
      onBlur={handleBlur}
    />
  );
};
