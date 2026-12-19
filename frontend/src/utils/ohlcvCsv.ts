export type OhlcvCsvCandle = {
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  timestamp: string;
};

function parseCsvRows(source: string): string[][] {
  const text = source.replace(/^\uFEFF/, "");
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;

  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (quoted) {
      if (char === '"' && text[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
      }
      continue;
    }

    if (char === '"' && field.length === 0) {
      quoted = true;
    } else if (char === ",") {
      row.push(field.trim());
      field = "";
    } else if (char === "\n") {
      row.push(field.trim());
      if (row.some(value => value.length > 0)) rows.push(row);
      row = [];
      field = "";
    } else if (char !== "\r") {
      field += char;
    }
  }

  if (quoted) throw new Error("CSV contains an unclosed quoted field.");
  row.push(field.trim());
  if (row.some(value => value.length > 0)) rows.push(row);
  return rows;
}

function normalizeTimestamp(raw: string, rowNumber: number): string {
  const value = raw.trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const date = new Date(value + "T00:00:00.000Z");
    if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value) {
      throw new Error("CSV row " + rowNumber + ": date is invalid.");
    }
    return date.toISOString();
  }

  if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(value)) {
    throw new Error("CSV row " + rowNumber + ": timestamp must include Z or an explicit UTC offset.");
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    throw new Error("CSV row " + rowNumber + ": timestamp is invalid.");
  }
  return date.toISOString();
}

export function parseOhlcvCsv(source: string): OhlcvCsvCandle[] {
  if (source.length > 5_000_000) throw new Error("CSV files must be 5 MB or smaller.");
  const rows = parseCsvRows(source);
  if (rows.length < 3) throw new Error("CSV must contain a header and at least two candle rows.");

  const headers = rows[0].map(value => value.toLowerCase().replace(/[\s_-]+/g, ""));
  const aliases: Record<string, string[]> = {
    timestamp: ["timestamp", "datetime", "date", "time"],
    open: ["open"],
    high: ["high"],
    low: ["low"],
    close: ["close", "adjclose"],
    volume: ["volume", "vol"],
  };
  const positions: Record<string, number> = {};
  for (const [field, names] of Object.entries(aliases)) {
    const matches = headers.map((header, index) => names.includes(header) ? index : -1).filter(index => index >= 0);
    if (matches.length !== 1) {
      throw new Error("CSV header must contain exactly one " + field + " column.");
    }
    positions[field] = matches[0];
  }

  const dataRows = rows.slice(1);
  if (dataRows.length > 2000) throw new Error("Trading analysis accepts at most 2,000 candles per import.");
  const candles: OhlcvCsvCandle[] = [];

  for (let index = 0; index < dataRows.length; index += 1) {
    const values = dataRows[index];
    const rowNumber = index + 2;
    if (values.length !== headers.length) {
      throw new Error("CSV row " + rowNumber + ": column count does not match the header.");
    }
    const numeric = (field: "open" | "high" | "low" | "close" | "volume") => {
      const raw = values[positions[field]];
      const parsed = Number(raw);
      if (!raw || !Number.isFinite(parsed)) {
        throw new Error("CSV row " + rowNumber + ": " + field + " must be a finite number.");
      }
      return parsed;
    };

    const candle: OhlcvCsvCandle = {
      open: numeric("open"),
      high: numeric("high"),
      low: numeric("low"),
      close: numeric("close"),
      volume: numeric("volume"),
      timestamp: normalizeTimestamp(values[positions.timestamp], rowNumber),
    };
    if (candle.open <= 0 || candle.high <= 0 || candle.low <= 0 || candle.close <= 0) {
      throw new Error("CSV row " + rowNumber + ": OHLC prices must be positive.");
    }
    if (candle.volume < 0) throw new Error("CSV row " + rowNumber + ": volume cannot be negative.");
    if (candle.high < Math.max(candle.open, candle.close) ||
        candle.low > Math.min(candle.open, candle.close) ||
        candle.high < candle.low) {
      throw new Error("CSV row " + rowNumber + ": OHLC range is inconsistent.");
    }
    const previous = candles[candles.length - 1];
    if (previous && candle.timestamp <= previous.timestamp) {
      throw new Error("CSV timestamps must be unique and strictly chronological (oldest first).");
    }
    candles.push(candle);
  }

  if (candles.length < 2) throw new Error("CSV must contain at least two valid candle rows.");
  return candles;
}
