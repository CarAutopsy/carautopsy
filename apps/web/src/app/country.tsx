"use client";
// Country (market) picker in the menu bar, next to DE | EN.
// Austria and Germany are live; every other European country is listed (EU, EEA,
// Switzerland, UK) but not yet available, so it can't be chosen.
export type Market = "AT" | "DE";

export const COUNTRIES = [
  { code: "AT", flag: "🇦🇹", name: "Austria", active: true },
  { code: "DE", flag: "🇩🇪", name: "Germany", active: true },
  { code: "BE", flag: "🇧🇪", name: "Belgium", active: false },
  { code: "BG", flag: "🇧🇬", name: "Bulgaria", active: false },
  { code: "HR", flag: "🇭🇷", name: "Croatia", active: false },
  { code: "CY", flag: "🇨🇾", name: "Cyprus", active: false },
  { code: "CZ", flag: "🇨🇿", name: "Czechia", active: false },
  { code: "DK", flag: "🇩🇰", name: "Denmark", active: false },
  { code: "EE", flag: "🇪🇪", name: "Estonia", active: false },
  { code: "FI", flag: "🇫🇮", name: "Finland", active: false },
  { code: "FR", flag: "🇫🇷", name: "France", active: false },
  { code: "GR", flag: "🇬🇷", name: "Greece", active: false },
  { code: "HU", flag: "🇭🇺", name: "Hungary", active: false },
  { code: "IS", flag: "🇮🇸", name: "Iceland", active: false },
  { code: "IE", flag: "🇮🇪", name: "Ireland", active: false },
  { code: "IT", flag: "🇮🇹", name: "Italy", active: false },
  { code: "LV", flag: "🇱🇻", name: "Latvia", active: false },
  { code: "LI", flag: "🇱🇮", name: "Liechtenstein", active: false },
  { code: "LT", flag: "🇱🇹", name: "Lithuania", active: false },
  { code: "LU", flag: "🇱🇺", name: "Luxembourg", active: false },
  { code: "MT", flag: "🇲🇹", name: "Malta", active: false },
  { code: "NL", flag: "🇳🇱", name: "Netherlands", active: false },
  { code: "NO", flag: "🇳🇴", name: "Norway", active: false },
  { code: "PL", flag: "🇵🇱", name: "Poland", active: false },
  { code: "PT", flag: "🇵🇹", name: "Portugal", active: false },
  { code: "RO", flag: "🇷🇴", name: "Romania", active: false },
  { code: "SK", flag: "🇸🇰", name: "Slovakia", active: false },
  { code: "SI", flag: "🇸🇮", name: "Slovenia", active: false },
  { code: "ES", flag: "🇪🇸", name: "Spain", active: false },
  { code: "SE", flag: "🇸🇪", name: "Sweden", active: false },
  { code: "CH", flag: "🇨🇭", name: "Switzerland", active: false },
  { code: "GB", flag: "🇬🇧", name: "United Kingdom", active: false },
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
        {COUNTRIES.filter((c) => c.active).map((c) => <option key={c.code} value={c.code}>{`${c.flag} ${c.name}`}</option>)}
        <optgroup label="Coming soon">
          {COUNTRIES.filter((c) => !c.active).map((c) => <option key={c.code} value={c.code} disabled>{`${c.flag} ${c.name}`}</option>)}
        </optgroup>
      </select>
    </label>
  );
}
