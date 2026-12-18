// The flows the API starts, and the date each one needs. The API checks the same list.
export const PIPELINE_FLOWS: { name: string; label: string; date?: "origin" | "window_end" }[] = [
  { name: "p02-validation", label: "P02 validation" },
  { name: "p03-features", label: "P03 features" },
  { name: "p04-training", label: "P04 training" },
  { name: "p06-forecast", label: "P06 forecast", date: "origin" },
  { name: "p07-monitoring", label: "P07 monitoring", date: "window_end" },
  { name: "p08-retraining", label: "P08 retraining" },
];

export function pipelineParameters(flow: string, datasetVersion: string, day: string): Record<string, string> {
  const parameters: Record<string, string> = { dataset_version: datasetVersion.trim() };
  const dateName = PIPELINE_FLOWS.find((item) => item.name === flow)?.date;
  if (dateName) parameters[dateName] = day;
  return parameters;
}
