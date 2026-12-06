import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router";

import { Layout } from "./components/Layout";
import { OverviewPage } from "./pages/OverviewPage";
import { SitesPage } from "./pages/SitesPage";
import { TrainPassDetailPage } from "./pages/TrainPassDetailPage";
import { TrainPassesPage } from "./pages/TrainPassesPage";
import { VehiclePassPage } from "./pages/VehiclePassPage";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 10_000, retry: 1 } },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<OverviewPage />} />
            <Route path="train-passes" element={<TrainPassesPage />} />
            <Route path="train-passes/:id" element={<TrainPassDetailPage />} />
            <Route path="vehicle-passes/:id" element={<VehiclePassPage />} />
            <Route path="sites" element={<SitesPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
