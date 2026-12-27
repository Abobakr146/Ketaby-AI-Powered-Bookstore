// Tiny concurrency limiter for PDF canvas rendering so a fast scroll does not
// start dozens of heavy render tasks at once.

export function createRenderQueue(limit = 2) {
  let active = 0;
  const waiting = [];

  const pump = () => {
    while (active < limit && waiting.length > 0) {
      const job = waiting.shift();
      active += 1;
      Promise.resolve()
        .then(job.task)
        .then(job.resolve, job.reject)
        .finally(() => {
          active -= 1;
          pump();
        });
    }
  };

  return {
    run(task) {
      return new Promise((resolve, reject) => {
        waiting.push({ task, resolve, reject });
        pump();
      });
    },
  };
}
