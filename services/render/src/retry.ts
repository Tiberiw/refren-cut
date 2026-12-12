/** Run `fn` up to `attempts` times; `onRetry` hears each failure that gets another try.
 *  Renders fail now and then for reasons outside the clip: Chrome drops in-flight requests, even to
 *  localhost, when Windows/WSL changes a network interface (net::ERR_NETWORK_CHANGED). One retry fixes it. */
export async function withRetry<T>(fn: () => Promise<T>, attempts: number,
                                   onRetry: (e: unknown) => void = () => undefined): Promise<T> {
  let last: unknown;
  for (let i = 0; i < attempts; i++) {
    try {
      return await fn();
    } catch (e) {
      last = e;
      if (i < attempts - 1) onRetry(e);
    }
  }
  throw last;
}
