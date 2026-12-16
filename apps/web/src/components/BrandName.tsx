"use client";

const logoSlugs: Record<string, string> = {
  Abarth: "abarth",
  "Alfa Romeo": "alfa-romeo",
  Alpine: "alpine",
  Audi: "audi",
  BMW: "bmw",
  BYD: "byd",
  Chery: "chery",
  Citroen: "citroen",
  Cupra: "cupra",
  Dacia: "dacia",
  Dongfeng: "dongfeng",
  "DS Automobiles": "ds-automobiles",
  EXEED: "exeed",
  Fiat: "fiat",
  Firefly: "firefly",
  Forthing: "forthing",
  "Forthing (DFM)": "forthing-dfm",
  Ford: "ford",
  GAC: "gac",
  Geely: "geely",
  Honda: "honda",
  Hyundai: "hyundai",
  JAECOO: "jaecoo",
  Jeep: "jeep",
  KGM: "kgm",
  Kia: "kia",
  Lancia: "lancia",
  "Land Rover": "land-rover",
  Leapmotor: "leapmotor",
  Lotus: "lotus",
  Maxus: "maxus",
  Mazda: "mazda",
  "Mercedes-Benz": "mercedes-benz",
  MG: "mg",
  MINI: "mini",
  Mitsubishi: "mitsubishi",
  NIO: "nio",
  Nissan: "nissan",
  OMODA: "omoda",
  Opel: "opel",
  Peugeot: "peugeot",
  Polestar: "polestar",
  Porsche: "porsche",
  Renault: "renault",
  Rimac: "rimac",
  "Rolls-Royce": "rolls-royce",
  SEAT: "seat",
  Skoda: "skoda",
  smart: "smart",
  Suzuki: "suzuki",
  Tesla: "tesla",
  Toyota: "toyota",
  Volkswagen: "volkswagen",
  Volvo: "volvo",
  XPeng: "xpeng",
};

export function BrandLogo({ make, size = 20, className }: { make: string | null | undefined; size?: 20 | 30; className?: string }) {
  const slug = make ? logoSlugs[make] : undefined;
  if (!slug) return null;

  return (
    <img
      className={`brand-logo${size === 30 ? " brand-logo-30" : ""}${className ? ` ${className}` : ""}`}
      src={`/brand-logos/${slug}.png`}
      alt=""
      width={size}
      height={size}
      loading="lazy"
      onError={(event) => event.currentTarget.remove()}
    />
  );
}

export function BrandName({ make }: { make: string | null | undefined }) {
  if (!make) return null;
  return <span className="brand-name"><BrandLogo make={make} />{make}</span>;
}
