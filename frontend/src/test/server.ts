import { setupServer } from "msw/node";

/** A mock API. Each test adds the handlers it needs with server.use(...). */
export const server = setupServer();
