// Positions correspond to piano-gl's 88-key chromatic layout.  Units are
// one white key in width from A0 through C8.
export const whiteWidth=1;
export const pitches=[...Array(88)].map((_,i)=>i+21);
const blackNames=new Set([1,3,6,8,10]);
export const isBlack=(pitch: number)=>blackNames.has(pitch%12);
export const whitePitches=pitches.filter(p=>!isBlack(p));
export const blackPitches=pitches.filter(isBlack);
const blackOffsets=[
  -31.4286,9.8214,37.3214,78.5714,106.0714,133.5714,174.8214,
  202.3214,243.5714,271.0714,298.5714,339.8214,367.3214,408.5714,
  436.0714,463.5714,504.8214,532.3214,573.5714,601.0714,628.5714,
  669.8214,697.3214,738.5714,766.0714,793.5714,834.8214,862.3214,
  903.5714,931.0714,958.5714,999.8214,1027.3214,1068.5714,1096.0714,1123.5714,
];
export const pitchPosition=Object.fromEntries([
  ...whitePitches.map((p,i)=>[p,i]),
  ...blackPitches.map((p,i)=>[p,blackOffsets[i]/23.571429+2]),
]);
