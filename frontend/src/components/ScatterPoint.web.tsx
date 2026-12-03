import { Circle } from 'react-native-svg';
import type { ScatterPointProps } from './ScatterPoint';

export function ScatterPoint({ x, y, empty, onPress }: ScatterPointProps) {
  // Le groupe DOM gère le clic sans transmettre de responders natifs au SVG web.
  return <g onClick={onPress} style={{ cursor: 'pointer' }}><Circle cx={x} cy={y} r={3.6} fill={empty ? '#be3744' : '#087c86'} fillOpacity={0.5} /></g>;
}
