// Render Volt Rally's 720-degree crank cycles. See docs/HOW-VOLT-WAS-BUILT.md.
// Input is Antonio-R1/engine-sound-generator (MIT), c76c5adb9e63f5a54fb0def3b97e8e0ac1a7dea1.
// Only the resulting sample values ship. Normal builds don't need Node or network access.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {runInNewContext} from 'node:vm';

if (process.argv.length !== 3) throw Error('Pass the path to engine-sound-generator');
const source = readFileSync(join(process.argv[2],
    'src/engine_sound_generator/engine_sound_generator_worklet.js'), 'utf8');
if (createHash('sha256').update(source).digest('hex') !==
    'bcf526407b6cd0a8514103682980d317f96c595ec58129664915a1dba0f0e522') {
    throw Error('Expected the worklet from c76c5adb9e63f5a54fb0def3b97e8e0ac1a7dea1');
}

// Provide the worklet's audio context and a repeatable intake noise source.
let Engine, seed;
const math = Object.create(Math);
math.random = () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 2 ** 32;
};
runInNewContext(source, {
    Math: math, sampleRate: 44100,
    AudioWorkletProcessor: class { port = {}; },
    registerProcessor(name, processor) { Engine = processor; },
});

// Garage order. Lengths are delays in samples at 44.1 kHz. These are
// sound-design choices for the game, not measured vehicle specifications.
//                      cylinders, intake, exhaust, header, pipe, ignition, muffler
const cars = [
    ['Fiero GT',         6, 64,  84,  69, 128, .021, [12, 17, 24, 29]],
    ['Trans Am',         8, 98, 132, 121, 239, .028, [21, 26, 32, 42]],
    ['Firebird Formula', 8, 77, 116,  94, 204, .022, [14, 21, 33, 46]],
    ['Mustang GT',       8, 85, 106, 146, 179, .019, [10, 14, 19, 27]],
    ['Camaro IROC-Z',    8, 72, 123, 109, 219, .024, [14, 22, 27, 38]],
    ['BMW M3 E30',       4, 51,  66,  79, 158, .015, [ 9, 13, 17, 21]],
    ['Wrangler',         6, 94, 126, 147, 193, .031, [22, 32, 41, 53]],
    ['280 GE',           6, 88, 111, 127, 254, .026, [24, 29, 44, 58]],
];

const period = 1470; // 44,100 * 120 / 3,600 rpm
const samples = 256;

function render([, cylinders, intake, exhaust, header, pipe, ignitionTime, muffler]) {
    const engine = new Engine({processorOptions: {
        cylinders, ignitionTime, intakeWaveguideLength: intake,
        exhaustWaveguideLength: exhaust, extractorWaveguideLength: header,
        intakeOpenReflectionFactor: .01, intakeClosedReflectionFactor: .95,
        exhaustOpenReflectionFactor: .01, exhaustClosedReflectionFactor: .95,
        straightPipeWaveguideLength: pipe, straightPipeReflectionFactor: .01,
        mufflerElementsLength: muffler, action: .08,
        outletWaveguideLength: 24, outletReflectionFactor: .01,
    }});
    // The worklet adds filtered 0..0.25 turns to each cylinder spacing.
    // Centre that jitter around zero so eight firings don't pair up as four.
    const crank = engine.crankshaftLowPassFilter;
    const filtered = crank.getFilteredValue.bind(crank);
    crank.getFilteredValue = x => (filtered(x) - .125) * .15;
    // Simulate unequal header paths to the near and far banks. The V8
    // sequence groups adjacent pulses on the same side of the exhaust.
    const banks = cylinders === 8 ? '01101001' : '01'.repeat(cylinders / 2);
    engine.cylinders.forEach((c, i) => {
        const guide = c.extractorWaveguide;
        const delay = Number(banks[i]) * Math.round(header * .6) + 3 * i;
        c.extractorWaveguide = new guide.constructor(header + delay, .01, .01);
    });
    const outputs = Array.from({length: 3}, () => [new Float32Array(16 * period)]);
    engine.process([], outputs, {rpm: [3600], throttle: [1]});
    return outputs.map(([channel]) => cycle(channel));
}

function cycle(data) {
    // Discard startup. Fold complete revolutions, then band-limit the
    // periodic signal before decimation. Circular filtering preserves the seam.
    if (!data.every(x => Math.abs(x) < 10)) throw Error('Unstable waveguide feedback');
    const folded = new Float64Array(period);
    for (let i = 8 * period; i < data.length; i++) folded[i % period] += data[i];
    const wave = new Float64Array(samples);
    for (let h = 1; h <= 80; h++) {
        const omega = 2 * Math.PI * h;
        let re = 0, im = 0;
        for (let i = 0; i < period; i++) {
            re += folded[i] * Math.cos(omega * i / period);
            im += folded[i] * Math.sin(omega * i / period);
        }
        // Keep the upper firing harmonics audible on small speakers.
        const gain = Math.min(h, 18) / (1 + (h / 43) ** 4);
        for (let i = 0; i < samples; i++) {
            const phase = omega * i / samples;
            wave[i] += gain * (re * Math.cos(phase) + im * Math.sin(phase));
        }
    }
    const rms = Math.sqrt(wave.reduce((sum, x) => sum + x*x, 0) / samples);
    return wave.map(x => x / rms);
}

function mix([intake, block, outlet], air, body, exhaust, level) {
    const signal = outlet.map((x, i) =>
        Math.tanh(air * intake[i] + body * block[i] + exhaust * x));
    const mean = signal.reduce((a, b) => a + b) / samples;
    const pcm = signal.map(x => Math.round(128 + level * (x - mean)));
    if (!pcm.every(x => x > 0 && x < 255)) throw Error('Clipped cycle');
    return pcm;
}

console.log('; Generated by tools/voltengine.mjs from Antonio-R1/engine-sound-generator.');
console.log('; One 256-sample four-stroke cycle per load, unsigned mono, garage order.');
for (const [index, car] of cars.entries()) {
    seed = 0x80880001 + index;
    const channels = render(car);
    for (const [label, wave] of [
        ['overrun', mix(channels, .10, .49, .24, 14)],
        ['power',   mix(channels, .42, .18, .86, 36)],
    ]) {
        console.log('; ' + car[0] + ' / ' + label);
        for (let i = 0; i < samples; i += 16) {
            console.log('    db ' + wave.slice(i, i + 16).join(','));
        }
    }
}
