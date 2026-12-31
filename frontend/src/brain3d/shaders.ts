// These two programs run on the graphics chip. For every screen pixel, the second one walks a
// straight line through the scan and colors the pixel by what it meets first ("ray marching").

export const VERTEX_SHADER = `#version 300 es
in vec2 corner;
out vec2 screen;
void main() {
  screen = corner;
  gl_Position = vec4(corner, 0, 1);
}`

export const FRAGMENT_SHADER = `#version 300 es
precision highp float;
precision highp sampler3D;

in vec2 screen;
out vec4 color;

// Each point of the scan: brightness, any tumor, active tumor, dead core.
uniform sampler3D scan;
uniform vec2 aspect;
uniform vec2 turn;       // left-right and up-down, in radians
uniform vec3 halfSize;   // the scan's box, longest side 1
uniform vec3 lookAt;
uniform float cut;       // share of the brain's height that is kept
uniform float glass;     // 0 solid brain, 1 see-through
uniform float tumor;     // 0 hidden, 1 shown
uniform float zoom;
uniform vec3 filmColor, coreColor, activeColor, swellingColor;

const float STEP = 0.009;

vec4 scanAt(vec3 p) {
  return texture(scan, vec3(-p.x / halfSize.x, p.z / halfSize.z, p.y / halfSize.y) * 0.5 + 0.5);
}

// Which way a surface faces: the direction in which the chosen channel fades fastest.
vec3 facing(vec3 p, vec4 channel) {
  vec2 e = vec2(0.016, 0);
  vec3 slope = vec3(
    dot(scanAt(p + e.xyy) - scanAt(p - e.xyy), channel),
    dot(scanAt(p + e.yxy) - scanAt(p - e.yxy), channel),
    dot(scanAt(p + e.yyx) - scanAt(p - e.yyx), channel));
  return -normalize(slope + 1e-5);
}

// A small random offset per pixel hides the bands that equal steps would leave.
float jitter(vec2 pixel) {
  return fract(sin(dot(pixel, vec2(12.9, 78.2))) * 43758.5);
}

vec3 sum = vec3(0);
float opacity = 0.0;

// Adds a layer behind everything met so far.
void addLayer(vec3 layer, float layerOpacity) {
  sum += (1.0 - opacity) * layer * layerOpacity;
  opacity += (1.0 - opacity) * layerOpacity;
}

vec3 cutFace(vec4 s) {
  vec3 face = vec3(pow(s.r, 0.8)) * 1.45;
  face = mix(face, swellingColor, tumor * 0.5 * step(0.5, s.g) * (1.0 - step(0.5, s.b + s.a)));
  face = mix(face, activeColor, tumor * 0.65 * step(0.5, s.b));
  return mix(face, coreColor, tumor * 0.65 * step(0.5, s.a));
}

void main() {
  float cy = cos(turn.x), sy = sin(turn.x), cp = cos(turn.y), sp = sin(turn.y);
  mat3 camera = mat3(cy, 0, -sy, 0, 1, 0, sy, 0, cy) * mat3(1, 0, 0, 0, cp, -sp, 0, sp, cp);
  vec3 ray = normalize(camera * vec3(screen * aspect, -3.2 * zoom));
  vec3 eye = camera * vec3(0, 0, 3.6) + lookAt;
  vec3 light = normalize(camera * vec3(-0.5, 0.7, 0.8));

  // Where the ray enters and leaves the box around the brain.
  vec3 top = vec3(halfSize.x, mix(-halfSize.y, halfSize.y, cut), halfSize.z);
  vec3 a = (-halfSize - eye) / ray, b = (top - eye) / ray;
  vec3 near = min(a, b), far = max(a, b);
  float enter = max(max(near.x, near.y), near.z);
  float leave = min(min(far.x, far.y), far.z);
  if (enter >= leave) {
    color = vec4(filmColor, 1);
    return;
  }

  bool metBrain = false, metSwelling = false, metActive = false, metCore = false;

  vec4 first = scanAt(eye + ray * (enter + 0.002));
  if (cut < 0.995 && enter == near.y && first.r > 0.1) {
    addLayer(cutFace(first), mix(1.0, 0.5, glass));
    metBrain = true;
  }

  for (float t = enter + STEP * jitter(gl_FragCoord.xy); t < leave && opacity < 0.98; t += STEP) {
    vec3 p = eye + ray * t;
    vec4 s = scanAt(p);

    if (!metBrain && s.r > 0.13) {
      metBrain = true;
      vec3 normal = facing(p, vec4(1, 0, 0, 0));
      float lit = max(dot(normal, light), 0.0);
      float rim = 1.0 - abs(dot(normal, ray));
      vec3 surface = vec3(0.80, 0.77, 0.75) * (0.13 + 0.8 * lit) * (0.55 + s.r * 0.9);
      surface = mix(surface, vec3(0.72, 0.8, 0.95), glass);
      addLayer(surface, mix(1.0, 0.05 + 0.4 * rim * rim, glass));
    }

    if (tumor < 0.01 || glass < 0.01) continue;
    float shown = tumor * glass;
    if (!metSwelling && s.g > 0.5) {
      metSwelling = true;
      float lit = max(dot(facing(p, vec4(0, 1, 0, 0)), light), 0.0);
      addLayer(swellingColor * (0.35 + 0.8 * lit), 0.42 * shown);
    }
    if (!metActive && s.b > 0.45) {
      metActive = true;
      float lit = max(dot(facing(p, vec4(0, 0, 1, 0)), light), 0.0);
      addLayer(activeColor * (0.35 + 0.8 * lit), 0.8 * shown);
    }
    if (!metCore && s.a > 0.5) {
      metCore = true;
      addLayer(coreColor, 0.9 * shown);
    }
  }
  color = vec4(sum + (1.0 - opacity) * filmColor, 1);
}`
