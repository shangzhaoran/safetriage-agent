import React, {useEffect, useState} from 'react';
import {Composition, continueRender, delayRender, staticFile} from 'remotion';
import {loadFont} from '@remotion/fonts';
import {Video, TOTAL_FRAMES} from './Video';

const FONT_LOADS: Array<[string, string, string]> = [
  ['Inter', 'fonts/inter-400.woff2', '400'],
  ['Inter', 'fonts/inter-600.woff2', '600'],
  ['Inter', 'fonts/inter-700.woff2', '700'],
  ['Inter', 'fonts/inter-800.woff2', '800'],
  ['JetBrains Mono', 'fonts/jbm-400.woff2', '400'],
  ['JetBrains Mono', 'fonts/jbm-700.woff2', '700'],
];

const Fonts: React.FC<{children: React.ReactNode}> = ({children}) => {
  const [handle] = useState(() => delayRender('loading fonts'));
  useEffect(() => {
    Promise.all(
      FONT_LOADS.map(([family, file, weight]) =>
        loadFont({family, url: staticFile(file), weight}).catch(() => null),
      ),
    ).then(() => {
      // Make sure the system CJK font is warm before first frame renders.
      const d = (document as any).fonts;
      const cjk = d ? d.load('28px "Noto Sans CJK SC"').catch(() => null) : Promise.resolve();
      Promise.resolve(cjk).then(() => continueRender(handle));
    });
  }, [handle]);
  return <>{children}</>;
};

export const Root: React.FC = () => {
  return (
    <Fonts>
      <Composition
        id="SafeTriageSOP"
        component={Video}
        durationInFrames={TOTAL_FRAMES}
        fps={60}
        width={1920}
        height={1080}
      />
    </Fonts>
  );
};
