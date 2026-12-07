import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { formatWeekLabel } from "../../utils/dateUtils";

export default function ConversationsChart({ data, duration }) {
  const formatXAxisLabel = (period) => {
    if (duration === "weekly") {
      return formatWeekLabel(period);
    }
    return period;
  };

  return (
    <div className="bg-white shadow rounded-lg p-6">
      <h2 className="text-lg font-medium text-gray-900 mb-4">
        Conversations Over Time
      </h2>
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="1 1" />
            <XAxis
              label={{ value: "Time" }}
              dataKey="period"
              tickFormatter={formatXAxisLabel}
              angle={0}
              textAnchor="end"
              height={80}
            />
            <YAxis
              label={{
                value: "Conversations",
                angle: -90,
                position: "insideLeft",
              }}
              allowDecimals={false}
            />
            <Tooltip
              labelFormatter={formatXAxisLabel}
              formatter={(value) => [value, "Conversations"]}
            />
            <Legend />
            <Bar
              dataKey="count"
              fill="#10b981"
              name="Conversations"
              radius={[8, 8, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-sm text-gray-500 mt-4">
        Number of new conversations started during each time period.
      </p>
    </div>
  );
}
