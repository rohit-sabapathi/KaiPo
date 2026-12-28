export const SPRING_SNAPPY = {
  type: 'spring',
  stiffness: 440,
  damping: 36,
  mass: 0.55,
};

export const SPRING_FAST = {
  duration: 0.18,
  ease: [0.22, 1, 0.36, 1],
};

export const FADE_UP = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.22, ease: [0.22, 1, 0.36, 1] },
};
