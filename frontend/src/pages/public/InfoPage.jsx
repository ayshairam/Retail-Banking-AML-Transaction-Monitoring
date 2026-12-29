import { LayerStack } from "../../components/GoldArt";

export default function InfoPage({ eyebrow, title, intro, children }) {
  return (
    <div className="-mt-[72px]">
      <section className="relative overflow-hidden pt-[72px] border-b border-white/[0.06]">
        <div className="absolute inset-0 bg-[radial-gradient(60%_80%_at_85%_30%,rgba(214,179,106,0.14),transparent_70%)]" aria-hidden="true" />
        <div className="relative max-w-[1140px] mx-auto px-5 md:px-8 py-16 md:py-24 grid gap-8 lg:grid-cols-[1fr_300px] items-center">
          <div className="animate-rise">
            <p className="eyebrow">{eyebrow}</p>
            <h1 className="font-serif text-[42px] md:text-[64px] font-semibold mt-4 leading-[1] tracking-[-0.015em]">{title}</h1>
            <p className="text-ink/65 mt-6 text-[16px] max-w-2xl leading-relaxed">{intro}</p>
          </div>
          <LayerStack className="hidden lg:block w-full h-auto animate-float-slow" />
        </div>
      </section>
      <div className="max-w-[1140px] mx-auto px-5 md:px-8 py-16 md:py-20 space-y-14">{children}</div>
    </div>
  );
}

export function Section({ title, children }) {
  return (
    <section className="grid gap-4 md:grid-cols-[280px_1fr] border-t border-white/[0.06] pt-10">
      <h2 className="font-serif text-[30px] leading-tight font-semibold">{title}</h2>
      <div className="text-[15px] text-ink/75 space-y-3 leading-relaxed">{children}</div>
    </section>
  );
}
