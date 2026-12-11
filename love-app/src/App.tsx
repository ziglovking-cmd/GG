import { useEffect, useMemo, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useInView,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "motion/react";
import "./App.css";

const BRAND = "Люблю";

const VERSES = [
  "тихо — будто мир задержал дыхание",
  "смело — без карты, только навстречу",
  "бережно — как свет, который не жжёт",
  "целиком — без остатка и условий",
];

const WHISPERS = [
  {
    mark: "в тишине",
    text: "Когда всё стихает, остаётся тепло — простое, без объяснений.",
  },
  {
    mark: "в мелочах",
    text: "В привычном жесте. В утреннем свете. В желании быть рядом.",
  },
  {
    mark: "в ожидании",
    text: "Сердце узнаёт шаги раньше, чем откроется дверь.",
  },
  {
    mark: "в свободе",
    text: "Любить — не держать. Давать пространство — и всё равно выбирать.",
  },
];

const WARMTH_WORDS = [
  "ещё чуть-чуть…",
  "вот так — ближе",
  "чувствую",
  "это и есть любовь",
];

type Blot = { id: number; x: number; y: number; size: number; rotate: number };

function Dust({ reduced }: { reduced: boolean | null }) {
  const motes = useMemo(
    () =>
      Array.from({ length: reduced ? 0 : 16 }, (_, i) => ({
        id: i,
        left: `${4 + ((i * 19) % 92)}%`,
        delay: `${(i % 9) * 0.85}s`,
        duration: `${11 + (i % 6) * 2.4}s`,
        size: 1.5 + (i % 4) * 0.7,
        opacity: 0.2 + (i % 5) * 0.08,
      })),
    [reduced],
  );

  return (
    <div className="dust" aria-hidden="true">
      {motes.map((m) => (
        <span
          key={m.id}
          className="mote"
          style={{
            left: m.left,
            animationDelay: m.delay,
            animationDuration: m.duration,
            width: m.size,
            height: m.size,
            opacity: m.opacity,
          }}
        />
      ))}
    </div>
  );
}

function BrandLetters({ reduced }: { reduced: boolean | null }) {
  return (
    <h1 className="brand" aria-label={BRAND}>
      {BRAND.split("").map((letter, index) => (
        <motion.span
          key={`${letter}-${index}`}
          className="letter"
          initial={reduced ? false : { opacity: 0, y: 40, filter: "blur(10px)" }}
          animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
          transition={{
            duration: 0.95,
            delay: 0.15 + index * 0.1,
            ease: [0.22, 1, 0.36, 1],
          }}
        >
          {letter}
        </motion.span>
      ))}
    </h1>
  );
}

function VerseLine({ text, delay }: { text: string; delay: number }) {
  const ref = useRef<HTMLLIElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.45, margin: "0px 0px -8% 0px" });

  return (
    <motion.li
      ref={ref}
      className={`verse-line${inView ? " visible" : ""}`}
      initial={{ opacity: 0, y: 36 }}
      animate={inView ? { opacity: 1, y: 0 } : undefined}
      transition={{ duration: 0.9, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {text}
    </motion.li>
  );
}

function WarmthHold({ reduced }: { reduced: boolean | null }) {
  const [holding, setHolding] = useState(false);
  const [heat, setHeat] = useState(0);
  const frame = useRef<number | null>(null);
  const last = useRef<number>(0);

  useEffect(() => {
    if (reduced) {
      setHeat(1);
      return;
    }

    const tick = (now: number) => {
      if (!last.current) last.current = now;
      const delta = (now - last.current) / 1000;
      last.current = now;

      setHeat((prev) => {
        const next = holding
          ? Math.min(1, prev + delta * 0.42)
          : Math.max(0, prev - delta * 0.28);
        return next;
      });

      frame.current = requestAnimationFrame(tick);
    };

    frame.current = requestAnimationFrame(tick);
    return () => {
      if (frame.current) cancelAnimationFrame(frame.current);
      last.current = 0;
    };
  }, [holding, reduced]);

  const wordIndex = Math.min(
    WARMTH_WORDS.length - 1,
    Math.floor(heat * (WARMTH_WORDS.length - 0.01)),
  );

  const scale = 1 + heat * 0.55;
  const glow = 18 + heat * 42;

  return (
    <div className="warmth">
      <p className="kicker">подержи</p>
      <motion.div
        className="warmth-stage"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          setHolding(true);
        }}
        onPointerUp={() => setHolding(false)}
        onPointerCancel={() => setHolding(false)}
        onPointerLeave={() => setHolding(false)}
        role="button"
        tabIndex={0}
        aria-label="Удерживай, чтобы почувствовать тепло"
        onKeyDown={(e) => {
          if (e.key === " " || e.key === "Enter") setHolding(true);
        }}
        onKeyUp={() => setHolding(false)}
      >
        <div
          className="warmth-ring outer"
          style={{
            transform: `scale(${1 + heat * 0.12})`,
            opacity: 0.35 + heat * 0.5,
          }}
        />
        <div
          className="warmth-ring"
          style={{
            transform: `scale(${1 + heat * 0.22})`,
            borderColor: `rgba(168, 79, 93, ${0.2 + heat * 0.55})`,
          }}
        />
        <div
          className="warmth-core"
          style={{
            transform: `scale(${scale}) rotate(${heat * 8}deg)`,
            boxShadow: `0 0 ${glow}px ${glow / 2}px rgba(168, 79, 93, ${0.15 + heat * 0.35})`,
          }}
        />
      </motion.div>
      <p className="warmth-hint">
        {heat < 0.05 ? "нажми и не отпускай" : "не отпускай"}
      </p>
      <AnimatePresence mode="wait">
        <motion.p
          key={wordIndex}
          className="warmth-words"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: heat > 0.08 ? 1 : 0, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.35 }}
        >
          {WARMTH_WORDS[wordIndex]}
        </motion.p>
      </AnimatePresence>
    </div>
  );
}

function DrawnHeart({ active }: { active: boolean }) {
  return (
    <svg
      className={`heart-draw${active ? " drawn" : ""}`}
      viewBox="0 0 64 58"
      aria-hidden="true"
    >
      <path d="M32 52C32 52 6 34.5 6 19.2C6 10.8 12.2 5 20 5C25.4 5 29.4 8 32 12.2C34.6 8 38.6 5 44 5C51.8 5 58 10.8 58 19.2C58 34.5 32 52 32 52Z" />
    </svg>
  );
}

export default function App() {
  const reduced = useReducedMotion();
  const [blots, setBlots] = useState<Blot[]>([]);
  const finaleRef = useRef<HTMLElement>(null);
  const finaleInView = useInView(finaleRef, { once: true, amount: 0.45 });
  const { scrollYProgress } = useScroll();
  const smooth = useSpring(scrollYProgress, { stiffness: 70, damping: 22 });
  const progressScale = useTransform(smooth, [0, 1], [0, 1]);
  const heroShift = useTransform(smooth, [0, 0.2], [0, -50]);
  const heroFade = useTransform(smooth, [0, 0.18], [1, 0.2]);

  useEffect(() => {
    if (reduced) return;

    const onPointer = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest("button, a, .warmth-stage")) return;

      const id = Date.now() + Math.random();
      setBlots((prev) => [
        ...prev.slice(-10),
        {
          id,
          x: event.clientX,
          y: event.clientY,
          size: 110 + Math.random() * 140,
          rotate: Math.random() * 60 - 30,
        },
      ]);
      window.setTimeout(() => {
        setBlots((prev) => prev.filter((b) => b.id !== id));
      }, 1600);
    };

    window.addEventListener("pointerdown", onPointer);
    return () => window.removeEventListener("pointerdown", onPointer);
  }, [reduced]);

  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="app">
      <div className="sky" aria-hidden="true">
        <div className="sky-glow" />
        <div className="sky-glow soft" />
      </div>
      <div className="grain" aria-hidden="true" />
      <Dust reduced={reduced} />

      <motion.div
        className="ink-progress"
        style={{ scaleX: progressScale }}
        aria-hidden="true"
      />

      <div className="ripple-layer" aria-hidden="true">
        <AnimatePresence>
          {blots.map((blot) => (
            <motion.span
              key={blot.id}
              className="ink-blot"
              style={{
                left: blot.x,
                top: blot.y,
                rotate: blot.rotate,
              }}
              initial={{ scale: 0.25, opacity: 0.9 }}
              animate={{ scale: blot.size / 16, opacity: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 1.45, ease: "easeOut" }}
            />
          ))}
        </AnimatePresence>
      </div>

      <main className="content">
        <section className="chapter hero" aria-label="Начало">
          <div className="hero-veil" aria-hidden="true" />
          <div className="hero-light" aria-hidden="true" />
          <motion.div
            className="hero-copy"
            style={reduced ? undefined : { y: heroShift, opacity: heroFade }}
          >
            <BrandLetters reduced={reduced} />
            <motion.p
              className="hand-aside"
              initial={reduced ? false : { opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 1, delay: 0.85 }}
            >
              без имён — только то, как люблю
            </motion.p>
            <motion.button
              className="enter"
              type="button"
              onClick={() => scrollTo("verse")}
              initial={reduced ? false : { opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.8, delay: 1.2 }}
            >
              читай дальше
            </motion.button>
          </motion.div>
          <div className="breath" aria-hidden="true" />
        </section>

        <section className="chapter" id="verse" aria-labelledby="verse-title">
          <div className="chapter-inner">
            <motion.p
              className="kicker"
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
            >
              так
            </motion.p>
            <motion.h2
              id="verse-title"
              className="sr-only"
              style={{
                position: "absolute",
                width: 1,
                height: 1,
                overflow: "hidden",
                clip: "rect(0 0 0 0)",
              }}
            >
              Так люблю
            </motion.h2>
            <ul className="verse">
              {VERSES.map((line, index) => (
                <VerseLine key={line} text={line} delay={index * 0.1} />
              ))}
            </ul>
          </div>
        </section>

        <section className="chapter" id="warmth" aria-label="Тепло">
          <div className="chapter-inner">
            <WarmthHold reduced={reduced} />
          </div>
        </section>

        <section className="chapter" id="whispers" aria-labelledby="whispers-title">
          <div className="chapter-inner">
            <motion.p
              className="kicker"
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
            >
              где живёт
            </motion.p>
            <h2
              id="whispers-title"
              style={{
                position: "absolute",
                width: 1,
                height: 1,
                overflow: "hidden",
                clip: "rect(0 0 0 0)",
              }}
            >
              Где живёт любовь
            </h2>
            <div className="whispers">
              {WHISPERS.map((item, index) => (
                <motion.article
                  key={item.mark}
                  className="whisper"
                  initial={{ opacity: 0, y: 36, filter: "blur(4px)" }}
                  whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                  viewport={{ once: true, amount: 0.55 }}
                  transition={{
                    duration: 0.9,
                    delay: index * 0.06,
                    ease: [0.22, 1, 0.36, 1],
                  }}
                >
                  <span className="whisper-mark">{item.mark}</span>
                  <p>{item.text}</p>
                </motion.article>
              ))}
            </div>
          </div>
        </section>

        <section
          className="chapter finale"
          id="end"
          ref={finaleRef}
          aria-labelledby="end-title"
        >
          <div className="finale-inner">
            <DrawnHeart active={finaleInView && !reduced} />
            <motion.h2
              id="end-title"
              className="finale-title"
              initial={{ opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.6 }}
              transition={{ duration: 1, delay: 0.35, ease: [0.22, 1, 0.36, 1] }}
            >
              Всегда
            </motion.h2>
            <motion.p
              className="finale-note"
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.9, delay: 0.55 }}
            >
              не словами — присутствием
            </motion.p>
            <motion.p
              className="finale-soft"
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 1, delay: 0.85 }}
            >
              и этого достаточно
            </motion.p>
          </div>
        </section>
      </main>
    </div>
  );
}
