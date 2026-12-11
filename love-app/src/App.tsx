import { useEffect, useMemo, useState } from "react";
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from "motion/react";
import "./App.css";

const LOVE_LINES = [
  "тихо — как дыхание рядом со сном",
  "смело — как шаг навстречу без карты",
  "бережно — как свет в ладонях",
  "целиком — без остатка и условий",
];

const FEELINGS = [
  {
    label: "в тишине",
    text: "Когда мир замолкает, остаётся только тепло — простое и настоящее.",
  },
  {
    label: "в мелочах",
    text: "В привычных жестах, в утреннем свете, в желании быть рядом.",
  },
  {
    label: "в ожидании",
    text: "В том, как сердце узнаёт шаги ещё до того, как дверь откроется.",
  },
  {
    label: "в свободе",
    text: "Любить — не держать. Любить — давать пространство и всё равно выбирать.",
  },
];

type Burst = { id: number; x: number; y: number };

function Petals({ reduced }: { reduced: boolean | null }) {
  const petals = useMemo(
    () =>
      Array.from({ length: reduced ? 0 : 12 }, (_, i) => ({
        id: i,
        left: `${6 + ((i * 17) % 88)}%`,
        delay: `${(i % 7) * 0.7}s`,
        duration: `${10 + (i % 5) * 2.2}s`,
        size: 10 + (i % 4) * 3,
        opacity: 0.35 + (i % 5) * 0.08,
      })),
    [reduced],
  );

  return (
    <div className="petals" aria-hidden="true">
      {petals.map((p) => (
        <span
          key={p.id}
          className="petal"
          style={{
            left: p.left,
            animationDelay: p.delay,
            animationDuration: p.duration,
            width: p.size,
            height: p.size * 1.25,
            opacity: p.opacity,
          }}
        />
      ))}
    </div>
  );
}

function RevealLine({
  children,
  delay = 0,
}: {
  children: string;
  delay?: number;
}) {
  return (
    <motion.li
      className="line"
      initial={{ opacity: 0, y: 28 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.6 }}
      transition={{ duration: 0.7, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.li>
  );
}

export default function App() {
  const reduced = useReducedMotion();
  const [openFeeling, setOpenFeeling] = useState<number | null>(0);
  const [bursts, setBursts] = useState<Burst[]>([]);
  const { scrollYProgress } = useScroll();
  const smooth = useSpring(scrollYProgress, { stiffness: 80, damping: 24 });
  const brandY = useTransform(smooth, [0, 0.2], [0, -40]);
  const brandOpacity = useTransform(smooth, [0, 0.18], [1, 0.35]);

  useEffect(() => {
    if (reduced) return;

    const onPointer = (event: PointerEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest("button, a")) return;

      const id = Date.now() + Math.random();
      setBursts((prev) => [...prev.slice(-8), { id, x: event.clientX, y: event.clientY }]);
      window.setTimeout(() => {
        setBursts((prev) => prev.filter((b) => b.id !== id));
      }, 900);
    };

    window.addEventListener("pointerdown", onPointer);
    return () => window.removeEventListener("pointerdown", onPointer);
  }, [reduced]);

  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="app">
      <div className="atmosphere" aria-hidden="true" />
      <Petals reduced={reduced} />

      <div className="burst-layer" aria-hidden="true">
        <AnimatePresence>
          {bursts.map((burst) => (
            <motion.span
              key={burst.id}
              className="touch-heart"
              style={{ left: burst.x, top: burst.y }}
              initial={{ scale: 0.4, opacity: 0.9, y: 0 }}
              animate={{ scale: 1.15, opacity: 0, y: -48 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.85, ease: "easeOut" }}
            />
          ))}
        </AnimatePresence>
      </div>

      <main className="content">
        <section className="hero" aria-label="Начало">
          <motion.div
            className="hero-inner"
            style={reduced ? undefined : { y: brandY, opacity: brandOpacity }}
          >
            <motion.h1
              className="brand"
              initial={reduced ? false : { opacity: 0, y: 36, filter: "blur(8px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
              transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }}
            >
              Люблю
            </motion.h1>
            <motion.p
              className="hero-line"
              initial={reduced ? false : { opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.9, delay: 0.25, ease: [0.22, 1, 0.36, 1] }}
            >
              о том, как люблю — без имён, только чувство
            </motion.p>
            <motion.button
              className="cta"
              type="button"
              onClick={() => scrollTo("how")}
              initial={reduced ? false : { opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.8, delay: 0.45 }}
              whileTap={{ scale: 0.97 }}
            >
              открой
            </motion.button>
          </motion.div>
          <p className="scroll-hint">листни</p>
        </section>

        <section className="section" id="how" aria-labelledby="how-title">
          <div className="section-inner">
            <motion.h2
              id="how-title"
              className="section-title"
              initial={{ opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.7 }}
              transition={{ duration: 0.7 }}
            >
              Так
            </motion.h2>
            <motion.p
              className="section-lead"
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.7 }}
              transition={{ duration: 0.7, delay: 0.1 }}
            >
              Любовь живёт в том, как она звучит — не громко, но верно.
            </motion.p>
            <ul className="lines">
              {LOVE_LINES.map((line, index) => (
                <RevealLine key={line} delay={index * 0.12}>
                  {line}
                </RevealLine>
              ))}
            </ul>
          </div>
        </section>

        <section className="section" id="feelings" aria-labelledby="feelings-title">
          <div className="section-inner">
            <motion.h2
              id="feelings-title"
              className="section-title"
              initial={{ opacity: 0, y: 24 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.7 }}
              transition={{ duration: 0.7 }}
            >
              Где
            </motion.h2>
            <motion.p
              className="section-lead"
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.7 }}
              transition={{ duration: 0.7, delay: 0.08 }}
            >
              Нажми — и почувствуй, где любовь становится заметной.
            </motion.p>
            <div className="feelings">
              {FEELINGS.map((feeling, index) => {
                const open = openFeeling === index;
                return (
                  <motion.button
                    key={feeling.label}
                    type="button"
                    className={`feeling${open ? " open" : ""}`}
                    onClick={() => setOpenFeeling(open ? null : index)}
                    initial={{ opacity: 0, y: 20 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: 0.4 }}
                    transition={{ duration: 0.55, delay: index * 0.08 }}
                    aria-expanded={open}
                  >
                    <span className="feeling-label">{feeling.label}</span>
                    <AnimatePresence initial={false}>
                      {open && (
                        <motion.p
                          className="feeling-text"
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: "auto" }}
                          exit={{ opacity: 0, height: 0 }}
                          transition={{ duration: 0.35 }}
                        >
                          {feeling.text}
                        </motion.p>
                      )}
                    </AnimatePresence>
                  </motion.button>
                );
              })}
            </div>
          </div>
        </section>

        <section className="section finale" id="end" aria-labelledby="end-title">
          <div className="section-inner">
            <motion.h2
              id="end-title"
              className="section-title"
              initial={{ opacity: 0, scale: 0.92 }}
              whileInView={{ opacity: 1, scale: 1 }}
              viewport={{ once: true, amount: 0.6 }}
              transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
            >
              Всегда
            </motion.h2>
            <motion.p
              className="finale-note"
              initial={{ opacity: 0, y: 18 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.6 }}
              transition={{ duration: 0.8, delay: 0.15 }}
            >
              не словами, а присутствием — и этого достаточно
            </motion.p>
          </div>
        </section>
      </main>
    </div>
  );
}
