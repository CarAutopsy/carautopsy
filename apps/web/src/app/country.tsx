"use client";
// Country (market) picker in the menu bar, next to DE | EN.
// Austria and Germany are live; Switzerland, France and Italy are listed but
// not yet available, so they can't be chosen.
export type Market = "AT" | "DE";

export const COUNTRIES = [
  { code: "AT", flag: "🇦🇹", name: "Austria", active: true },
  { code: "DE", flag: "🇩🇪", name: "Germany", active: true },
  { code: "CH", flag: "🇨🇭", name: "Switzerland", active: false },
  { code: "FR", flag: "🇫🇷", name: "France", active: false },
  { code: "IT", flag: "🇮🇹", name: "Italy", active: false },
] as const;

export function CountryPicker({ value, onChange }: { value: Market; onChange: (m: Market) => void }) {
  return (
    <label className="country-picker" data-testid="country-picker">
      <span className="sr-only">Country</span>
      <select
        name="market"
        aria-label="Country"
        value={value}
        onChange={(e) => {
          const c = COUNTRIES.find((x) => x.code === e.target.value);
          if (c?.active) onChange(c.code as Market);
        }}
      >
        {COUNTRIES.map((c) => (
          <option key={c.code} value={c.code} disabled={!c.active}>
            {c.flag} {c.name}{c.active ? "" : " (coming soon)"}
          </option>
        ))}
      </select>
    </label>
  );
}
