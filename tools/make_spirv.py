"""Generates the standalone SPIR-V shaders used by Nirqoba Graphics tests.

The modules are assembled directly from instruction words, so neither glslc nor
glslang is required to build or test the graphics package. Every module targets
SPIR-V 1.5 with a single `main` entry point and only the capabilities a core
Vulkan 1.0 graphics pipeline needs.

Run from the repository root:

    python tools/make_spirv.py

Outputs are written to `tests/shaders/` and committed so tests do not need
Python at run time.
"""
import struct
from pathlib import Path

MAGIC = 0x07230203
VERSION_1_5 = 0x00010500

# Opcodes.
OP_ENTRY_POINT = 15
OP_EXECUTION_MODE = 16
OP_CAPABILITY = 17
OP_TYPE_VOID = 19
OP_TYPE_INT = 21
OP_TYPE_FLOAT = 22
OP_TYPE_VECTOR = 23
OP_TYPE_IMAGE = 25
OP_TYPE_SAMPLER = 26
OP_TYPE_SAMPLED_IMAGE = 27
OP_TYPE_STRUCT = 30
OP_TYPE_POINTER = 32
OP_TYPE_FUNCTION = 33
OP_CONSTANT = 43
OP_CONSTANT_COMPOSITE = 44
OP_FUNCTION = 54
OP_FUNCTION_END = 56
OP_VARIABLE = 59
OP_LOAD = 61
OP_STORE = 62
OP_ACCESS_CHAIN = 65
OP_DECORATE = 71
OP_MEMBER_DECORATE = 72
OP_COMPOSITE_CONSTRUCT = 80
OP_COMPOSITE_EXTRACT = 81
OP_IMAGE_SAMPLE_IMPLICIT_LOD = 87
OP_CONVERT_U_TO_F = 112
OP_FADD = 129
OP_FSUB = 131
OP_FMUL = 133
OP_SHIFT_LEFT_LOGICAL = 196
OP_BITWISE_AND = 199
OP_LABEL = 248
OP_RETURN = 253

# Storage classes.
SC_UNIFORM_CONSTANT = 0
SC_INPUT = 1
SC_UNIFORM = 2
SC_OUTPUT = 3
SC_PUSH_CONSTANT = 9

# Execution models.
EM_VERTEX = 0
EM_FRAGMENT = 4

# Execution modes.
EXEC_ORIGIN_UPPER_LEFT = 7

# Decorations.
DEC_BLOCK = 2
DEC_BUILTIN = 11
DEC_LOCATION = 30
DEC_BINDING = 33
DEC_DESCRIPTOR_SET = 34
DEC_OFFSET = 35

# Built-ins.
BI_POSITION = 0
BI_VERTEX_INDEX = 42


def inst(op, *operands):
    return [((1 + len(operands)) << 16) | op, *[int(o) & 0xFFFFFFFF for o in operands]]


def f32(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def string_words(text):
    raw = text.encode("utf-8") + b"\x00"
    while len(raw) % 4 != 0:
        raw += b"\x00"
    return [struct.unpack("<I", raw[i:i + 4])[0] for i in range(0, len(raw), 4)]


class Builder:
    def __init__(self):
        self.next_id = 1
        self.entry_points = []
        self.execution_modes = []
        self.annotations = []
        self.types_and_consts = []
        self.globals = []
        self.function_words = None

    def new_id(self):
        value = self.next_id
        self.next_id += 1
        return value

    def add_type(self, op, *operands):
        result = self.new_id()
        self.types_and_consts.append(inst(op, result, *operands))
        return result

    def add_const(self, type_id, value_word):
        result = self.new_id()
        self.types_and_consts.append(inst(OP_CONSTANT, type_id, result, value_word))
        return result

    def add_const_composite(self, type_id, *constituents):
        result = self.new_id()
        self.types_and_consts.append(
            inst(OP_CONSTANT_COMPOSITE, type_id, result, *constituents)
        )
        return result

    def add_variable(self, ptr_type, storage_class):
        result = self.new_id()
        self.globals.append(inst(OP_VARIABLE, ptr_type, result, storage_class))
        return result

    def decorate(self, target, decoration, *values):
        self.annotations.append(inst(OP_DECORATE, target, decoration, *values))

    def member_decorate(self, struct_id, member, decoration, *values):
        self.annotations.append(
            inst(OP_MEMBER_DECORATE, struct_id, member, decoration, *values)
        )

    def entry_point(self, model, fn_id, name, interfaces):
        self.entry_points.append(
            inst(OP_ENTRY_POINT, model, fn_id, *string_words(name), *interfaces)
        )

    def execution_mode(self, fn_id, mode, *literals):
        self.execution_modes.append(inst(OP_EXECUTION_MODE, fn_id, mode, *literals))

    def finish(self, function_words):
        body = []
        body += inst(OP_CAPABILITY, 1)  # Shader
        body += inst(OP_MEMORY_MODEL := 14, 0, 1)  # Logical, GLSL450
        for entry in self.entry_points:
            body += entry
        for mode in self.execution_modes:
            body += mode
        for annotation in self.annotations:
            body += annotation
        for item in self.types_and_consts:
            body += item
        for glob in self.globals:
            body += glob
        body += function_words
        header = [MAGIC, VERSION_1_5, 0, self.next_id, 0]
        return header + body


def emit_load(words, result_type, result_id, pointer_id):
    words += inst(OP_LOAD, result_type, result_id, pointer_id)


def emit_extract(words, result_type, result_id, composite_id, index):
    words += inst(OP_COMPOSITE_EXTRACT, result_type, result_id, composite_id, index)


def build_fullscreen_vertex(with_uv, model=EM_VERTEX):
    """Full-screen triangle from gl_VertexIndex.

    Positions (-1,-1), (3,-1), (-1,3) cover the viewport with a single
    triangle. The optional second output is `vec2 uv`, equal to (pos + 1) / 2.
    `model` overrides the entry-point execution model so tests can build an
    unsupported-stage module.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    ptr_in_uint = b.add_type(OP_TYPE_POINTER, SC_INPUT, uint_t)
    ptr_out_vec2 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_one_u = b.add_const(uint_t, 1)
    c_two_u = b.add_const(uint_t, 2)
    c_zero_f = b.add_const(float_t, f32(0.0))
    c_one_f = b.add_const(float_t, f32(1.0))
    c_two_f = b.add_const(float_t, f32(2.0))

    gl_vertex = b.add_variable(ptr_in_uint, SC_INPUT)
    b.decorate(gl_vertex, DEC_BUILTIN, BI_VERTEX_INDEX)
    gl_pos = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(gl_pos, DEC_BUILTIN, BI_POSITION)
    out_uv = 0
    if with_uv:
        out_uv = b.add_variable(ptr_out_vec2, SC_OUTPUT)
        b.decorate(out_uv, DEC_LOCATION, 0)

    fn_id = b.new_id()
    interfaces = [gl_vertex, gl_pos]
    if with_uv:
        interfaces.append(out_uv)
    b.entry_point(model, fn_id, "main", interfaces)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    idx = b.new_id()
    emit_load(w, uint_t, idx, gl_vertex)
    shifted = b.new_id()
    w += inst(OP_SHIFT_LEFT_LOGICAL, uint_t, shifted, idx, c_one_u)
    x_bits = b.new_id()
    w += inst(OP_BITWISE_AND, uint_t, x_bits, shifted, c_two_u)
    x = b.new_id()
    w += inst(OP_CONVERT_U_TO_F, float_t, x, x_bits)
    y_bits = b.new_id()
    w += inst(OP_BITWISE_AND, uint_t, y_bits, idx, c_two_u)
    y = b.new_id()
    w += inst(OP_CONVERT_U_TO_F, float_t, y, y_bits)
    if with_uv:
        uv = b.new_id()
        w += inst(OP_COMPOSITE_CONSTRUCT, vec2_t, uv, x, y)
        w += inst(OP_STORE, out_uv, uv)
    x2 = b.new_id()
    w += inst(OP_FMUL, float_t, x2, x, c_two_f)
    y2 = b.new_id()
    w += inst(OP_FMUL, float_t, y2, y, c_two_f)
    px = b.new_id()
    w += inst(OP_FSUB, float_t, px, x2, c_one_f)
    py = b.new_id()
    w += inst(OP_FSUB, float_t, py, y2, c_one_f)
    pos = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, pos, px, py, c_zero_f, c_one_f)
    w += inst(OP_STORE, gl_pos, pos)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_solid_fragment(r, g, bl, a):
    """Fragment shader writing one constant RGBA color."""
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c0 = b.add_const(float_t, f32(0.0))
    c1 = b.add_const(float_t, f32(1.0))
    color = b.add_const_composite(vec4_t, c1 if r else c0, c1 if g else c0,
                                  c1 if bl else c0, c1 if a else c0)

    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(EM_FRAGMENT, fn_id, "main", [out_color])
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_color_vertex():
    """Vertex shader: location 0 vec3 position, location 1 vec3 color."""
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_out_vec3 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec3_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)
    c_one = b.add_const(float_t, f32(1.0))

    in_pos = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_pos, DEC_LOCATION, 0)
    in_color = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_color, DEC_LOCATION, 1)
    out_color = b.add_variable(ptr_out_vec3, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)
    gl_pos = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(gl_pos, DEC_BUILTIN, BI_POSITION)

    fn_id = b.new_id()
    b.entry_point(EM_VERTEX, fn_id, "main", [in_pos, in_color, out_color, gl_pos])

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    pos3 = b.new_id()
    emit_load(w, vec3_t, pos3, in_pos)
    col3 = b.new_id()
    emit_load(w, vec3_t, col3, in_color)
    px = b.new_id()
    emit_extract(w, float_t, px, pos3, 0)
    py = b.new_id()
    emit_extract(w, float_t, py, pos3, 1)
    pz = b.new_id()
    emit_extract(w, float_t, pz, pos3, 2)
    pos4 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, pos4, px, py, pz, c_one)
    w += inst(OP_STORE, gl_pos, pos4)
    w += inst(OP_STORE, out_color, col3)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_color_fragment():
    """Fragment shader: interpolated location 0 vec3 color to RGBA."""
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)
    c_one = b.add_const(float_t, f32(1.0))

    in_color = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_color, DEC_LOCATION, 0)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(EM_FRAGMENT, fn_id, "main", [in_color, out_color])
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    col3 = b.new_id()
    emit_load(w, vec3_t, col3, in_color)
    cr = b.new_id()
    emit_extract(w, float_t, cr, col3, 0)
    cg = b.new_id()
    emit_extract(w, float_t, cg, col3, 1)
    cb = b.new_id()
    emit_extract(w, float_t, cb, col3, 2)
    col4 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, col4, cr, cg, cb, c_one)
    w += inst(OP_STORE, out_color, col4)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_block_fragment(storage_class, set_number, binding_number):
    """Fragment shader reading vec4 from a uniform or push-constant block."""
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    block_t = b.add_type(OP_TYPE_STRUCT, vec4_t)
    ptr_block = b.add_type(OP_TYPE_POINTER, storage_class, block_t)
    ptr_vec4 = b.add_type(OP_TYPE_POINTER, storage_class, vec4_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)
    zero_u = b.add_const(b.add_type(OP_TYPE_INT, 32, 0), 0)

    block = b.add_variable(ptr_block, storage_class)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    if storage_class == SC_UNIFORM:
        b.decorate(block, DEC_DESCRIPTOR_SET, set_number)
        b.decorate(block, DEC_BINDING, binding_number)

    fn_id = b.new_id()
    b.entry_point(EM_FRAGMENT, fn_id, "main", [block, out_color])
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    tint_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_vec4, tint_ptr, block, zero_u)
    tint = b.new_id()
    emit_load(w, vec4_t, tint, tint_ptr)
    w += inst(OP_STORE, out_color, tint)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_texture_fragment():
    """Fragment shader sampling a combined image sampler at location 0 uv."""
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    image_t = b.add_type(OP_TYPE_IMAGE, float_t, 1, 0, 0, 0, 1, 1)
    sampler_t = b.add_type(OP_TYPE_SAMPLER)
    sampled_t = b.add_type(OP_TYPE_SAMPLED_IMAGE, image_t)
    ptr_uc_sampled = b.add_type(OP_TYPE_POINTER, SC_UNIFORM_CONSTANT, sampled_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    tex = b.add_variable(ptr_uc_sampled, SC_UNIFORM_CONSTANT)
    b.decorate(tex, DEC_DESCRIPTOR_SET, 0)
    b.decorate(tex, DEC_BINDING, 0)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 0)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(EM_FRAGMENT, fn_id, "main", [tex, in_uv, out_color])
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    combined = b.new_id()
    emit_load(w, sampled_t, combined, tex)
    color = b.new_id()
    w += inst(OP_IMAGE_SAMPLE_IMPLICIT_LOD, vec4_t, color, combined, uv)
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def to_bytes(words):
    return b"".join(struct.pack("<I", w & 0xFFFFFFFF) for w in words)


def main():
    out = Path(__file__).resolve().parent.parent / "tests" / "shaders"
    out.mkdir(parents=True, exist_ok=True)
    modules = {
        "fullscreen.vert.spv": build_fullscreen_vertex(False),
        "fullscreen_uv.vert.spv": build_fullscreen_vertex(True),
        "solid.frag.spv": build_solid_fragment(True, False, False, True),
        "color.vert.spv": build_color_vertex(),
        "color.frag.spv": build_color_fragment(),
        "uniform.frag.spv": build_block_fragment(SC_UNIFORM, 0, 0),
        "push.frag.spv": build_block_fragment(SC_PUSH_CONSTANT, 0, 0),
        "texture.frag.spv": build_texture_fragment(),
        "unsupported_stage.spv": build_fullscreen_vertex(False, 3),
    }
    for name, words in modules.items():
        (out / name).write_bytes(to_bytes(words))
        print(f"wrote {name}: {len(words)} words")


if __name__ == "__main__":
    main()
