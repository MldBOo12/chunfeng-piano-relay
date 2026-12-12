export type Note = [on: number, off: number, pitch: number, velocity: number, hand: number, bar: number, chapter: number, pedalEnd: number];
export type Chapter = {
  name: string; school: string; example: string; touch: string; color: string; left: string;
  sprite: number; start?: number; end?: number;
};
export type Timing = {
  title:string;
  intro: number; scoreEnd: number; duration: number; fps: number; notes: Note[]; switches: number[];
  hits: number[]; markers: number[]; sections: Chapter[]; opening: Chapter;
};
export type Rig = {width: number; height: number; axisX: number; rearY: number; frontY: number; touchY: number};
export type KeyFrameTable = Record<string, number[][]>;
export type CameraTable = number[][];
export type VideoProps = {timing: Timing; rigs: Rig[]; keyframes: KeyFrameTable; cameras: CameraTable};
export const clamp = (x: number) => Math.max(0, Math.min(1, x));
export const smooth = (x: number) => { const y = clamp(x); return y*y*(3-2*y); };
export function upperBound(values: number[], t: number) {
  let a=0, b=values.length;
  while (a<b) {
    const i=(a+b)>>>1;
    if (values[i]<=t) a=i+1;
    else b=i;
  }
  return a;
}
