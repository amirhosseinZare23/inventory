import { createBrowserRouter } from "react-router-dom";

import { HomePage } from "./HomePage";
import { AppLayout } from "./layout/AppLayout";

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [{ path: "/", element: <HomePage /> }],
  },
]);
