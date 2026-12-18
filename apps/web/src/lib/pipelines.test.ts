import { describe, expect, it } from "vitest";

import { pipelineParameters } from "./pipelines";

describe("pipelineParameters", () => {
  it("sends only the dataset version for flows without a date", () => {
    expect(pipelineParameters("p02-validation", " 0123456789abcdef ", "2011-04-30")).toEqual({
      dataset_version: "0123456789abcdef",
    });
  });

  it("names the date the way each flow expects", () => {
    expect(pipelineParameters("p06-forecast", "0123456789abcdef", "2011-04-30")).toEqual({
      dataset_version: "0123456789abcdef",
      origin: "2011-04-30",
    });
    expect(pipelineParameters("p07-monitoring", "0123456789abcdef", "2011-04-30")).toEqual({
      dataset_version: "0123456789abcdef",
      window_end: "2011-04-30",
    });
  });
});
