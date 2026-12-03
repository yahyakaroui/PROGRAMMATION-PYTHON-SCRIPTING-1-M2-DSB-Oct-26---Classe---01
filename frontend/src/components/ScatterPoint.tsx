import { Circle } from 'react-native-svg';

export interface ScatterPointProps { x: number; y: number; empty: boolean; onPress: () => void }
export function ScatterPoint({ x, y, empty, onPress }: ScatterPointProps) {
  return <>
    <Circle cx={x} cy={y} r={10} fill="transparent" onPress={onPress} />
    <Circle cx={x} cy={y} r={3.6} fill={empty ? '#be3744' : '#087c86'} fillOpacity={0.5} pointerEvents="none" />
  </>;
}
