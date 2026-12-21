import React from 'react';
import {Composition} from 'remotion';
import {FPS, H, W} from './kit/safe';
import {CLAY_DEFAULT, ClayCity, clayCityMetadata} from './looks/clay-city/ClayCity';
import {DEEP_DEFAULT, DeepTime, deepTimeMetadata} from './looks/deep-time/DeepTime';
import {GLOW_DEFAULT, GlowWorld, glowWorldMetadata} from './looks/glow-world/GlowWorld';
import {ICEBERG_DEFAULT, Iceberg, icebergMetadata} from './looks/iceberg/Iceberg';
import {MATH_DEFAULT, MathSpace, mathSpaceMetadata} from './looks/math-space/MathSpace';
import {MONEY_DEFAULT, MoneyStack, moneyStackMetadata} from './looks/money-stack/MoneyStack';
import {SCALE_DEFAULT, ScaleLineup, scaleLineupMetadata} from './looks/scale-lineup/ScaleLineup';
import {STAT_DEFAULT, StatChart, statChartMetadata} from './looks/stat-chart/StatChart';
import {TIMELINE_DEFAULT, Timeline, timelineMetadata} from './looks/timeline/Timeline';
import {PENCIL_DEFAULT, PencilBlueprint, pencilMetadata} from './looks/pencil-blueprint/PencilBlueprint';
import {ISOMETRIC_DEFAULT, IsometricFlow, isometricMetadata} from './looks/isometric-flow/IsometricFlow';
import {MAP_DEFAULT, MapRoute, mapRouteMetadata} from './looks/map-route/MapRoute';
import {TEARDOWN_DEFAULT, ExplodedTeardown, teardownMetadata} from './looks/exploded-teardown/ExplodedTeardown';
import {BLUE_DEFAULT, BlueGrid, blueGridMetadata} from './looks/blue-grid/BlueGrid';
import {HOLOGRAM_DEFAULT, Hologram, hologramMetadata} from './looks/hologram/Hologram';
import {TOY_SOLDIERS_DEFAULT, ToySoldiers, toySoldiersMetadata} from './looks/toy-soldiers/ToySoldiers';
import {RED_RELIEF_DEFAULT, RedRelief, redReliefMetadata} from './looks/red-relief/RedRelief';

// Every look is one composition: tools/make/motion.py renders a shot by naming it and giving it its props (ShotProps).
export const Root: React.FC = () => (
  <>
    <Composition id="stat-chart" component={StatChart} width={W} height={H} fps={FPS} durationInFrames={STAT_DEFAULT.frames}
      defaultProps={STAT_DEFAULT} calculateMetadata={statChartMetadata} />
    <Composition id="timeline" component={Timeline} width={W} height={H} fps={FPS} durationInFrames={TIMELINE_DEFAULT.frames}
      defaultProps={TIMELINE_DEFAULT} calculateMetadata={timelineMetadata} />
    <Composition id="math-space" component={MathSpace} width={W} height={H} fps={FPS} durationInFrames={MATH_DEFAULT.frames}
      defaultProps={MATH_DEFAULT} calculateMetadata={mathSpaceMetadata} />
    <Composition id="scale-lineup" component={ScaleLineup} width={W} height={H} fps={FPS} durationInFrames={SCALE_DEFAULT.frames}
      defaultProps={SCALE_DEFAULT} calculateMetadata={scaleLineupMetadata} />
    <Composition id="money-stack" component={MoneyStack} width={W} height={H} fps={FPS} durationInFrames={MONEY_DEFAULT.frames}
      defaultProps={MONEY_DEFAULT} calculateMetadata={moneyStackMetadata} />
    <Composition id="iceberg" component={Iceberg} width={W} height={H} fps={FPS} durationInFrames={ICEBERG_DEFAULT.frames}
      defaultProps={ICEBERG_DEFAULT} calculateMetadata={icebergMetadata} />
    <Composition id="clay-city" component={ClayCity} width={W} height={H} fps={FPS} durationInFrames={CLAY_DEFAULT.frames}
      defaultProps={CLAY_DEFAULT} calculateMetadata={clayCityMetadata} />
    <Composition id="glow-world" component={GlowWorld} width={W} height={H} fps={FPS} durationInFrames={GLOW_DEFAULT.frames}
      defaultProps={GLOW_DEFAULT} calculateMetadata={glowWorldMetadata} />
    <Composition id="deep-time" component={DeepTime} width={W} height={H} fps={FPS} durationInFrames={DEEP_DEFAULT.frames}
      defaultProps={DEEP_DEFAULT} calculateMetadata={deepTimeMetadata} />
    <Composition id="pencil-blueprint" component={PencilBlueprint} width={W} height={H} fps={FPS} durationInFrames={PENCIL_DEFAULT.frames}
      defaultProps={PENCIL_DEFAULT} calculateMetadata={pencilMetadata} />
    <Composition id="isometric-flow" component={IsometricFlow} width={W} height={H} fps={FPS} durationInFrames={ISOMETRIC_DEFAULT.frames}
      defaultProps={ISOMETRIC_DEFAULT} calculateMetadata={isometricMetadata} />
    <Composition id="map-route" component={MapRoute} width={W} height={H} fps={FPS} durationInFrames={MAP_DEFAULT.frames}
      defaultProps={MAP_DEFAULT} calculateMetadata={mapRouteMetadata} />
    <Composition id="exploded-teardown" component={ExplodedTeardown} width={W} height={H} fps={FPS} durationInFrames={TEARDOWN_DEFAULT.frames}
      defaultProps={TEARDOWN_DEFAULT} calculateMetadata={teardownMetadata} />
    <Composition id="blue-grid" component={BlueGrid} width={W} height={H} fps={FPS} durationInFrames={BLUE_DEFAULT.frames}
      defaultProps={BLUE_DEFAULT} calculateMetadata={blueGridMetadata} />
    <Composition id="hologram" component={Hologram} width={W} height={H} fps={FPS} durationInFrames={HOLOGRAM_DEFAULT.frames}
      defaultProps={HOLOGRAM_DEFAULT} calculateMetadata={hologramMetadata} />
    <Composition id="toy-soldiers" component={ToySoldiers} width={W} height={H} fps={FPS} durationInFrames={TOY_SOLDIERS_DEFAULT.frames}
      defaultProps={TOY_SOLDIERS_DEFAULT} calculateMetadata={toySoldiersMetadata} />
    <Composition id="red-relief" component={RedRelief} width={W} height={H} fps={FPS} durationInFrames={RED_RELIEF_DEFAULT.frames}
      defaultProps={RED_RELIEF_DEFAULT} calculateMetadata={redReliefMetadata} />
  </>
);
