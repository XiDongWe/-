// FSRS-6 with the same relearning rules as backend/review.py.
export type Review = {
  rating: number;
  reviews: number;
  interval: number;
  due: string;
  first?: number;
  studyDay?: string;
  last?: string;
  stability?: number;
  difficulty?: number;
  lapses?: number;
};
const w = [
  0.212, 1.2931, 2.3065, 8.2956, 6.4133, 0.8334, 3.0194, 0.001, 1.8722, 0.1666,
  0.796, 1.4835, 0.0614, 0.2629, 1.6483, 0.6014, 1.8729, 0.5425, 0.0912, 0.0658,
  0.1542,
];
const initial = (g: number) => w[4] - Math.exp(w[5] * (g - 1)) + 1;
const bounded = (n: number, min: number, max: number) =>
  Number(Math.max(min, Math.min(n, max)).toFixed(6));
export function schedule(
  last: Partial<Review> | undefined,
  g: number,
  at = Date.now(),
): Review {
  let sameDay = false;
  let stability = w[g - 1],
    difficulty = initial(g),
    lapses = last?.lapses || 0;
  if (last?.reviews) {
    const gap = last.interval!;
    const previous = last.last
      ? Date.parse(last.last)
      : Date.parse(last.due!) - gap * 60000;
    const days = Math.max(0, (at - previous) / 86400000);
    const s = last.stability ?? Math.max(0.212, gap / 1440);
    const d = last.difficulty ?? Math.max(1, initial(last.rating ?? 3));
    const damped = d - (w[6] * (g - 3) * (10 - d)) / 9;
    difficulty = w[7] * initial(4) + (1 - w[7]) * damped;
    if (days < 1) {
      sameDay = true;
      difficulty = Math.max(d, difficulty);
      const gain = Math.exp(w[17] * (g - 3 + w[18])) * s ** -w[19];
      stability = g < 3 ? s * Math.min(1, gain) : s;
    } else {
      const recall = (1 + ((0.9 ** (-1 / w[20]) - 1) * days) / s) ** -w[20];
      if (g === 1) {
        lapses++;
        stability = Math.min(
          s,
          w[11] *
            d ** -w[12] *
            ((s + 1) ** w[13] - 1) *
            Math.exp(w[14] * (1 - recall)),
        );
      } else {
        const bonus = g === 2 ? w[15] : g === 4 ? w[16] : 1;
        stability =
          s *
          (1 +
            Math.exp(w[8]) *
              (11 - d) *
              s ** -w[9] *
              (Math.exp(w[10] * (1 - recall)) - 1) *
              bonus);
      }
    }
  }
  stability = bounded(stability, 0.1, 3650);
  let interval = g === 1 ? 10 : 1440 * Math.max(1, Math.round(stability));
  if (g > 1 && (last?.rating === 1 || (last?.interval === 1440 && sameDay)))
    interval = 1440;
  const studyDay = new Date(at + 8 * 3600000).toISOString().slice(0, 10);
  const first = last?.studyDay === studyDay ? (last.first ?? g) : g;
  return {
    studyDay,
    first,
    rating: g,
    reviews: (last?.reviews || 0) + 1,
    interval,
    stability,
    difficulty: bounded(difficulty, 1, 10),
    lapses,
    last: new Date(at).toISOString(),
    due: new Date(at + interval * 60000).toISOString(),
  };
}
export function when(minutes: number) {
  return minutes < 1440 ? minutes + " 分钟" : minutes / 1440 + " 天";
}
