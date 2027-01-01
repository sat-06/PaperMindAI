/** Return an effect cleanup that retires all callbacks for this request. */
export function loadLatest<T>(
  load: () => Promise<T>,
  accept: (result: T) => void,
  fail: (error: unknown) => void,
  finish: () => void,
) {
  let current = true;
  async function run() {
    try {
      const result = await load();
      if (current) accept(result);
    } catch (error) {
      if (current) fail(error);
    } finally {
      if (current) finish();
    }
  }
  void run();
  return () => { current = false; };
}
