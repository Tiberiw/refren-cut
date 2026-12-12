/** A frame fetch that failed because the network flapped (Chrome drops in-flight requests, even to localhost,
 *  when Windows/WSL resets an interface, e.g. on a phone hotspot). Remotion retries a frame whose error says
 *  ERR_NETWORK_CHANGED, but OffthreadVideo rewrites the message to "Failed to fetch … disk space is low" and the
 *  whole render fails. Put the token back so only the frame is retried. Other errors stay as they are. */
export function retryableFetchError(err: Error): Error {
  if (!err.message.includes("Failed to fetch")) return err;
  return new Error(`${err.message} (net::ERR_NETWORK_CHANGED: retrying the frame)`, { cause: err });
}
