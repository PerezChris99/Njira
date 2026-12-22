import { useEffect, useState } from "react";
import { ArrowDownRight, Phone } from "lucide-react";

const slides = [
  { src: "/images/depot-dawn.svg", alt: "Truck waiting at a depot before a return journey", title: "A return journey should pay." },
  { src: "/images/east-africa-road.svg", alt: "An open highway through the East African landscape", title: "Make the road work both ways." },
  { src: "/images/loading-cargo.svg", alt: "Cargo being prepared for a truck", title: "Find the next load by voice." },
];

export default function ParallaxHero() {
  const [active, setActive] = useState(0);
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return undefined;
    const interval = window.setInterval(() => setActive((value) => (value + 1) % slides.length), 6000);
    const onScroll = () => setOffset(Math.min(window.scrollY * 0.18, 90));
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => { window.clearInterval(interval); window.removeEventListener("scroll", onScroll); };
  }, []);

  return (
    <section className="relative isolate min-h-[290px] overflow-hidden rounded-[26px] bg-[#152330] sm:min-h-[340px]">
      {slides.map((slide, index) => (
        <img key={slide.src} src={slide.src} alt={index === active ? slide.alt : ""}
          aria-hidden={index !== active} className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-1000 ${index === active ? "opacity-100" : "opacity-0"}`}
          style={{ transform: `translateY(${offset}px) scale(1.08)` }} />
      ))}
      <div className="hero-shade absolute inset-0" />
      <div className="relative z-10 flex min-h-[290px] max-w-2xl flex-col items-start justify-center p-7 text-white sm:min-h-[340px] sm:p-10">
        <span className="mb-4 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[11px] font-semibold tracking-[.16em] text-yellow-200">RETURN-LOAD DISPATCH</span>
        <p className="font-display text-3xl font-extrabold leading-tight sm:text-4xl">{slides[active].title}</p>
        <p className="mt-3 max-w-lg text-sm leading-6 text-white/75 sm:text-base">A driver calls. Njira finds a real available load, reserves it on confirmation, and texts both sides.</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <a href="#marketplace" className="button-primary">View marketplace <ArrowDownRight size={16} /></a>
          <span className="inline-flex items-center gap-2 rounded-xl border border-white/25 px-4 py-3 text-sm font-semibold text-white"><Phone size={15} /> Voice-first. SMS follow-up.</span>
        </div>
      </div>
      <div className="absolute bottom-5 right-6 z-10 flex gap-1.5" aria-label={`Slide ${active + 1} of ${slides.length}`}>
        {slides.map((slide, index) => <button key={slide.src} aria-label={`Show slide ${index + 1}`} onClick={() => setActive(index)} className={`h-1.5 rounded-full transition-all ${active === index ? "w-7 bg-sun" : "w-2 bg-white/50"}`} />)}
      </div>
    </section>
  );
}
