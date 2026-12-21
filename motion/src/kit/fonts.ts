import {useLayoutEffect, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';

// The typefaces your looks name, all free (OFL; Permanent Marker: Apache), kept in public/fonts with their licences
// (public/fonts/fonts.lock.json: where each file came from and its fingerprint). Loaded from this folder, never from
// the internet, so every render looks the same.
type Face = {file: string; weight: string; stretch?: string};

const VF = (dir: string, name: string, weight: string, stretch?: string): Face[] => [
  {file: `fonts/${dir}/${name}`, weight, stretch},
];

export const FAMILIES: Record<string, Face[]> = {
  'Inter Tight': VF('intertight', 'InterTight-VF.ttf', '100 900'),
  'IBM Plex Mono': (['Regular', 'Medium', 'SemiBold', 'Bold'] as const).map((w, i) => ({
    file: `fonts/ibmplexmono/IBMPlexMono-${w}.ttf`,
    weight: String([400, 500, 600, 700][i]),
  })),
  'Schibsted Grotesk': VF('schibstedgrotesk', 'SchibstedGrotesk-VF.ttf', '400 900'),
  'JetBrains Mono': VF('jetbrainsmono', 'JetBrainsMono-VF.ttf', '100 800'),
  Sora: VF('sora', 'Sora-VF.ttf', '100 800'),
  Montserrat: VF('montserrat', 'Montserrat-VF.ttf', '100 900'),
  Nunito: VF('nunito', 'Nunito-VF.ttf', '200 1000'),
  'Permanent Marker': VF('permanentmarker', 'PermanentMarker-Regular.ttf', '400'),
  'IM Fell English SC': VF('imfellenglishsc', 'IMFellEnglishSC-Regular.ttf', '400'),
  'Source Sans 3': VF('sourcesans3', 'SourceSans3-VF.ttf', '200 900'),
  'Plus Jakarta Sans': VF('plusjakartasans', 'PlusJakartaSans-VF.ttf', '200 800'),
  Figtree: VF('figtree', 'Figtree-VF.ttf', '300 900'),
  'Instrument Sans': VF('instrumentsans', 'InstrumentSans-VF.ttf', '400 700', '75% 100%'),
  Inter: VF('inter', 'Inter-VF.ttf', '100 900'),
  'IBM Plex Sans': VF('ibmplexsans', 'IBMPlexSans-VF.ttf', '100 700', '85% 100%'),
  'Barlow Semi Condensed': (['Medium', 'SemiBold'] as const).map((w, i) => ({
    file: `fonts/barlowsemicondensed/BarlowSemiCondensed-${w}.ttf`,
    weight: String([500, 600][i]),
  })),
};

// Every look shows captions, so their typeface is always loaded with the look's own (a look that forgot it once got
// its captions in a fallback serif, measured wrong: Step 2's style reel).
export const CAPTION_FAMILY = 'Inter Tight';
const withCaptions = (names: string[]): string[] => [...new Set([...names, CAPTION_FAMILY])];

const loading = new Map<string, Promise<void>>();

const loadFamily = (name: string): Promise<void> => {
  let p = loading.get(name);
  if (!p) {
    const faces = FAMILIES[name];
    if (!faces) throw new Error(`No typeface called ${name} in public/fonts`);
    p = Promise.all(
      faces.map(async (f) => {
        const face = new FontFace(name, `url(${staticFile(f.file)}) format('truetype')`, {
          weight: f.weight,
          ...(f.stretch ? {stretch: f.stretch} : {}),
        });
        await face.load();
        document.fonts.add(face);
      }),
    ).then(() => undefined);
    loading.set(name, p);
  }
  return p;
};

/** Loads the families (once), and the captions' own; for calculateMetadata, which measures text before a frame is drawn. */
export const loadFamilies = (names: string[]): Promise<void> =>
  Promise.all(withCaptions(names).map(loadFamily)).then(() => undefined);

/** Holds every frame until the families (and the captions' own) are in. */
export const useFonts = (names: string[]): boolean => {
  const key = withCaptions(names).join('|');
  const [ready, setReady] = useState(false);
  useLayoutEffect(() => {
    const handle = delayRender(`Loading the typefaces ${key}`);
    loadFamilies(key.split('|').filter(Boolean))
      .then(() => {
        setReady(true);
        continueRender(handle);
      })
      .catch((e) => {
        continueRender(handle);
        throw e;
      });
  }, [key]);
  return ready;
};
