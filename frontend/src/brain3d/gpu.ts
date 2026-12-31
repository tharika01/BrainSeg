import type { SampleScan } from '../scan/sampleScan.ts'
import { FRAGMENT_SHADER, VERTEX_SHADER } from './shaders.ts'

function buildProgram(gl: WebGL2RenderingContext): WebGLProgram | undefined {
  const program = gl.createProgram()
  const sources = [
    [gl.VERTEX_SHADER, VERTEX_SHADER],
    [gl.FRAGMENT_SHADER, FRAGMENT_SHADER],
  ] as const
  for (const [type, source] of sources) {
    const shader = gl.createShader(type)
    if (!shader) {
      return undefined
    }
    gl.shaderSource(shader, source)
    gl.compileShader(shader)
    gl.attachShader(program, shader)
    // Only marks it: the shader goes when the program does.
    gl.deleteShader(shader)
  }
  gl.linkProgram(program)
  return gl.getProgramParameter(program, gl.LINK_STATUS) === true ? program : undefined
}

/** One triangle, larger than the screen, so the second program runs for every pixel. */
function coverScreen(gl: WebGL2RenderingContext, program: WebGLProgram): WebGLBuffer {
  const buffer = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
  const corner = gl.getAttribLocation(program, 'corner')
  gl.enableVertexAttribArray(corner)
  gl.vertexAttribPointer(corner, 2, gl.FLOAT, false, 0, 0)
  return buffer
}

/** Packs brightness, any tumor, active tumor and dead core into the four channels of a point. */
function packScan({ images, mask }: SampleScan): Uint8Array {
  const packed = new Uint8Array(mask.length * 4)
  mask.forEach((region, i) => {
    packed[4 * i] = images.t1c[i] ?? 0
    packed[4 * i + 1] = region > 0 ? 255 : 0
    packed[4 * i + 2] = region === 4 ? 255 : 0
    packed[4 * i + 3] = region === 1 ? 255 : 0
  })
  return packed
}

function uploadScan(gl: WebGL2RenderingContext, scan: SampleScan): WebGLTexture {
  const texture = gl.createTexture()
  const target = gl.TEXTURE_3D
  gl.bindTexture(target, texture)
  gl.texImage3D(target, 0, gl.RGBA8, ...scan.size, 0, gl.RGBA, gl.UNSIGNED_BYTE, packScan(scan))
  for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) {
    gl.texParameteri(target, filter, gl.LINEAR)
  }
  for (const wrap of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) {
    gl.texParameteri(target, wrap, gl.CLAMP_TO_EDGE)
  }
  return texture
}

export interface BrainOnGpu {
  /** Sets one named input of the drawing program: a number, or a list of two or three. */
  set: (name: string, value: number | number[]) => void
  draw: (width: number, height: number) => void
  free: () => void
}

/** Puts the scan on the graphics chip. Returns nothing if this browser or device can't. */
export function putBrainOnGpu(canvas: HTMLCanvasElement, scan: SampleScan): BrainOnGpu | undefined {
  const gl = canvas.getContext('webgl2', { antialias: false })
  const program = gl ? buildProgram(gl) : undefined
  if (!gl || !program) {
    return undefined
  }
  gl.useProgram(program)
  const buffer = coverScreen(gl, program)
  const texture = uploadScan(gl, scan)

  return {
    set(name, value) {
      const [x = 0, y, z] = typeof value === 'number' ? [value] : value
      const location = gl.getUniformLocation(program, name)
      if (y === undefined) {
        gl.uniform1f(location, x)
      } else if (z === undefined) {
        gl.uniform2f(location, x, y)
      } else {
        gl.uniform3f(location, x, y, z)
      }
    },
    draw(width, height) {
      gl.viewport(0, 0, width, height)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
    },
    free() {
      gl.deleteTexture(texture)
      gl.deleteBuffer(buffer)
      gl.deleteProgram(program)
    },
  }
}
