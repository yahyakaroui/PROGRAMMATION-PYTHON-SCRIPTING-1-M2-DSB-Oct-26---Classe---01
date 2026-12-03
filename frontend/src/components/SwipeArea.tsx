import { useMemo, PropsWithChildren } from 'react';
import { PanResponder, StyleProp, View, ViewStyle } from 'react-native';
import { router, usePathname } from 'expo-router';
import { isHorizontalSwipe, swipeDestination } from '../utils/pageSwipe';

/** Ne jamais envelopper la WebView : Leaflet reste propriétaire de ses gestes. */
export function SwipeArea({ children, style, testID }: PropsWithChildren<{ style?: StyleProp<ViewStyle>; testID?: string }>) {
  const page = usePathname();
  const responder = useMemo(() => PanResponder.create({
    onMoveShouldSetPanResponder: (_, gesture) => isHorizontalSwipe(gesture.dx, gesture.dy, gesture.numberActiveTouches),
    onMoveShouldSetPanResponderCapture: (_, gesture) => isHorizontalSwipe(gesture.dx, gesture.dy, gesture.numberActiveTouches),
    onPanResponderRelease: (_, gesture) => {
      const destination = swipeDestination(page, gesture.dx, gesture.dy);
      if (destination) router.navigate(destination);
    },
  }), [page]);
  return <View style={style} testID={testID} {...responder.panHandlers}>{children}</View>;
}
