import { memo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Line, Text as SvgText } from 'react-native-svg';
import { Domain, PlotPoint, project, ticks } from '../utils/scatter';
import { ScatterPoint } from './ScatterPoint';

const format = (n: number) => n.toLocaleString('fr-FR', { maximumFractionDigits: 1 });
const LEFT = 40, RIGHT = 305, TOP = 12, BOTTOM = 194;

export const ScatterPlot = memo(function ScatterPlot({ points, xDomain, yDomain, xLabel, yLabel, testID }: {
  points: PlotPoint[]; xDomain: Domain; yDomain: Domain; xLabel: string; yLabel: string; testID: string;
}) {
  const [selection, setSelection] = useState<{ indices: number[]; offset: number } | null>(null);
  const point = selection ? points[selection.indices[selection.offset]] : null;
  function select(index: number) {
    const target = points[index];
    // Les stations superposées restent toutes consultables, sans déplacer leurs valeurs.
    const indices = points.flatMap((p, i) => p.x === target.x && p.y === target.y ? [i] : []);
    setSelection({ indices, offset: indices.indexOf(index) });
  }
  return <View testID={testID} style={styles.chart}>
    <Text style={styles.axis}>{yLabel}</Text>
    <Svg width="100%" height={225} viewBox="0 0 320 228" accessibilityLabel={`${points.length} stations représentées. ${xLabel} ; ${yLabel}`}>
      {ticks(yDomain).map(value => {
        const y = project(value, yDomain, BOTTOM, TOP);
        return <ViewlessGrid key={`y-${value}`} y={y} value={value} />;
      })}
      <Line x1={LEFT} x2={LEFT} y1={TOP} y2={BOTTOM} stroke="#718b91" />
      <Line x1={LEFT} x2={RIGHT} y1={BOTTOM} y2={BOTTOM} stroke="#718b91" />
      {ticks(xDomain).map(value => {
        const x = project(value, xDomain, LEFT, RIGHT);
        return <SvgText key={`x-${value}`} x={x} y={BOTTOM + 20} textAnchor="middle" fontSize={10} fill="#45636a">{format(value)}</SvgText>;
      })}
      {points.map((p, index) => <ScatterPoint key={p.id} x={project(p.x, xDomain, LEFT, RIGHT)} y={project(p.y, yDomain, BOTTOM, TOP)} empty={p.empty} onPress={() => select(index)} />)}
      {point && <Circle cx={project(point.x, xDomain, LEFT, RIGHT)} cy={project(point.y, yDomain, BOTTOM, TOP)} r={7} stroke="#123b42" strokeWidth={2} fill="none" pointerEvents="none" />}
    </Svg>
    <Text style={[styles.axis, styles.xAxis]}>{xLabel}</Text>
    <View style={styles.legend}><View style={[styles.dot, { backgroundColor: '#087c86' }]} /><Text style={styles.caption}>Vélos disponibles</Text><View style={[styles.dot, { backgroundColor: '#be3744' }]} /><Text style={styles.caption}>Station vide</Text></View>
    <Text style={styles.caption}>Touchez un point pour voir la station. Les points transparents révèlent les superpositions.</Text>
    {point && <View style={styles.tooltip} testID={`${testID}-tooltip`} accessibilityLiveRegion="polite">
      <Text style={styles.name}>{point.name}</Text><Text style={styles.detail}>{point.detail}</Text>
      {selection && selection.indices.length > 1 && <Text style={styles.caption}>{selection.offset + 1} / {selection.indices.length} stations {selection.indices.length === points.length ? 'à explorer' : 'à ces coordonnées'}</Text>}
    </View>}
    <View style={styles.actions}>
      <Pressable accessibilityRole="button" onPress={() => setSelection({ indices: points.map((_, i) => i), offset: 0 })} style={styles.button}><Text style={styles.link}>Explorer les stations</Text></Pressable>
      {selection && selection.indices.length > 1 && <Pressable accessibilityRole="button" onPress={() => setSelection({ ...selection, offset: (selection.offset + 1) % selection.indices.length })} style={styles.button}><Text style={styles.link}>Station suivante</Text></Pressable>}
    </View>
  </View>;
});

function ViewlessGrid({ y, value }: { y: number; value: number }) {
  return <>
    <Line x1={LEFT} x2={RIGHT} y1={y} y2={y} stroke="#dfe9e6" />
    <SvgText x={LEFT - 6} y={y + 3} textAnchor="end" fontSize={10} fill="#45636a">{format(value)}</SvgText>
  </>;
}
const styles = StyleSheet.create({
  chart: { gap: 8 }, axis: { fontSize: 11, color: '#45636a', fontWeight: '600' }, xAxis: { textAlign: 'center', marginTop: -8 },
  legend: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', columnGap: 6, rowGap: 4, marginTop: 6 },
  dot: { width: 7, height: 7, borderRadius: 4 }, caption: { fontSize: 11, color: '#526b70', lineHeight: 16 },
  tooltip: { backgroundColor: '#edf7f5', borderRadius: 10, padding: 12, gap: 6 }, name: { color: '#123b42', fontWeight: '700', fontSize: 13 },
  detail: { color: '#34565e', fontSize: 12, lineHeight: 18 }, actions: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 16 },
  button: { minHeight: 44, justifyContent: 'center' }, link: { fontSize: 12, color: '#08707a', fontWeight: '700' },
});
