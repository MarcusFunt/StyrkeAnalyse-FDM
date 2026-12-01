import * as echarts from "echarts/core";
import { LineChart, ScatterChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, TitleComponent, TooltipComponent } from "echarts/components";
import ReactECharts from "echarts-for-react/lib/core";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption, EChartsType } from "echarts";

echarts.use([LineChart, ScatterChart, DataZoomComponent, GridComponent, TitleComponent, TooltipComponent, CanvasRenderer]);

export default function ResultsChart({ option, label, onReady }: {
  option: EChartsOption; label: string; onReady?: (chart: EChartsType) => void;
}) {
  return (
    <div role="img" aria-label={label}>
      <ReactECharts echarts={echarts} option={option} style={{ height: 304, width: "100%" }} notMerge lazyUpdate onChartReady={onReady} />
    </div>
  );
}
