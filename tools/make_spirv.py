"""Generates the standalone SPIR-V shaders used by Nirqoba Graphics tests.

The modules are assembled directly from instruction words, so neither glslc nor
glslang is required to build or test the graphics package. Every module targets
SPIR-V 1.5 with a single `main` entry point and only the capabilities a core
Vulkan 1.0 graphics pipeline needs.

Run from the repository root:

    python tools/make_spirv.py

Outputs are written to `tests/shaders/` and `examples/rotating_cube/shaders/`
and committed so tests and examples do not need Python at run time.
"""
import struct
from pathlib import Path

MAGIC = 0x07230203
VERSION_1_5 = 0x00010500

# Opcodes.
OP_EXT_INST_IMPORT = 11
OP_EXT_INST = 12
OP_ENTRY_POINT = 15
OP_EXECUTION_MODE = 16
OP_CAPABILITY = 17
OP_TYPE_VOID = 19
OP_TYPE_INT = 21
OP_TYPE_FLOAT = 22
OP_TYPE_VECTOR = 23
OP_TYPE_MATRIX = 24
OP_TYPE_IMAGE = 25
OP_TYPE_SAMPLER = 26
OP_TYPE_SAMPLED_IMAGE = 27
OP_TYPE_RUNTIME_ARRAY = 29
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
OP_IMAGE_SAMPLE_EXPLICIT_LOD = 88
OP_CONVERT_U_TO_F = 112
OP_FADD = 129
OP_FSUB = 131
OP_FMUL = 133
OP_VECTOR_TIMES_SCALAR = 142
OP_MATRIX_TIMES_VECTOR = 145
OP_DOT = 148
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
SC_STORAGE_BUFFER = 12

# Execution models.
EM_VERTEX = 0
EM_FRAGMENT = 4
EM_COMPUTE = 5

# Execution modes.
EXEC_ORIGIN_UPPER_LEFT = 7
EXEC_LOCAL_SIZE = 17

# Decorations.
DEC_BLOCK = 2
DEC_COL_MAJOR = 5
DEC_ARRAY_STRIDE = 6
DEC_MATRIX_STRIDE = 7
DEC_BUILTIN = 11
DEC_NON_WRITABLE = 24
DEC_LOCATION = 30
DEC_BINDING = 33
DEC_DESCRIPTOR_SET = 34
DEC_OFFSET = 35

# Built-ins.
BI_POSITION = 0
BI_GLOBAL_INVOCATION_ID = 28
BI_VERTEX_INDEX = 42

# GLSL.std.450 extended instruction numbers.
GLSL_FMAX = 40

# Image operand masks.
IMAGE_OPERAND_LOD = 0x2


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
        self.ext_inst_imports = []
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

    def import_ext_inst(self, name):
        result = self.new_id()
        self.ext_inst_imports.append(
            inst(OP_EXT_INST_IMPORT, result, *string_words(name))
        )
        return result

    def entry_point(self, model, fn_id, name, interfaces):
        self.entry_points.append(
            inst(OP_ENTRY_POINT, model, fn_id, *string_words(name), *interfaces)
        )

    def execution_mode(self, fn_id, mode, *literals):
        self.execution_modes.append(inst(OP_EXECUTION_MODE, fn_id, mode, *literals))

    def finish(self, function_words):
        body = []
        body += inst(OP_CAPABILITY, 1)  # Shader
        for ext in self.ext_inst_imports:
            body += ext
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


def build_explicit_lod_fragment():
    """Fragment shader sampling a combined image sampler at a chosen LOD.

    Set 0 binding 0 is a combined image sampler. Input location 0 is uv. A
    single push-constant float at byte offset 0 supplies the LOD used by
    `OpImageSampleExplicitLod`, so the same pipeline can probe any mip level.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    image_t = b.add_type(OP_TYPE_IMAGE, float_t, 1, 0, 0, 0, 1, 1)
    sampled_t = b.add_type(OP_TYPE_SAMPLED_IMAGE, image_t)
    ptr_uc_sampled = b.add_type(OP_TYPE_POINTER, SC_UNIFORM_CONSTANT, sampled_t)
    push_t = b.add_type(OP_TYPE_STRUCT, float_t)
    ptr_pc_push = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, push_t)
    ptr_pc_float = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, float_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)

    tex = b.add_variable(ptr_uc_sampled, SC_UNIFORM_CONSTANT)
    b.decorate(tex, DEC_DESCRIPTOR_SET, 0)
    b.decorate(tex, DEC_BINDING, 0)
    lod_block = b.add_variable(ptr_pc_push, SC_PUSH_CONSTANT)
    b.decorate(push_t, DEC_BLOCK)
    b.member_decorate(push_t, 0, DEC_OFFSET, 0)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 0)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(
        EM_FRAGMENT, fn_id, "main", [tex, lod_block, in_uv, out_color]
    )
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    combined = b.new_id()
    emit_load(w, sampled_t, combined, tex)
    lod_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_float, lod_ptr, lod_block, c_zero_u)
    lod = b.new_id()
    emit_load(w, float_t, lod, lod_ptr)
    color = b.new_id()
    w += inst(
        OP_IMAGE_SAMPLE_EXPLICIT_LOD,
        vec4_t,
        color,
        combined,
        uv,
        IMAGE_OPERAND_LOD,
        lod,
    )
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_mesh_vertex():
    """Vertex shader for the rotating textured cube example.

    Inputs: location 0 vec3 position, location 1 vec2 uv, location 2 vec3 normal.
    Push constants: column-major `mat4 mvp` at offset 0 and `mat4 model` at
    offset 64 (128 bytes total). Outputs: location 0 vec2 uv, location 1 vec3
    world-space normal, and the built-in clip position.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    mat4_t = b.add_type(OP_TYPE_MATRIX, vec4_t, 4)
    block_t = b.add_type(OP_TYPE_STRUCT, mat4_t, mat4_t)
    ptr_pc_block = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, block_t)
    ptr_pc_mat4 = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, mat4_t)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_out_vec3 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec3_t)
    ptr_out_vec2 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)
    c_one_u = b.add_const(uint_t, 1)
    c_zero_f = b.add_const(float_t, f32(0.0))
    c_one_f = b.add_const(float_t, f32(1.0))

    block = b.add_variable(ptr_pc_block, SC_PUSH_CONSTANT)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_COL_MAJOR)
    b.member_decorate(block_t, 0, DEC_MATRIX_STRIDE, 16)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    b.member_decorate(block_t, 1, DEC_COL_MAJOR)
    b.member_decorate(block_t, 1, DEC_MATRIX_STRIDE, 16)
    b.member_decorate(block_t, 1, DEC_OFFSET, 64)

    in_pos = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_pos, DEC_LOCATION, 0)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 1)
    in_normal = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_normal, DEC_LOCATION, 2)
    out_uv = b.add_variable(ptr_out_vec2, SC_OUTPUT)
    b.decorate(out_uv, DEC_LOCATION, 0)
    out_normal = b.add_variable(ptr_out_vec3, SC_OUTPUT)
    b.decorate(out_normal, DEC_LOCATION, 1)
    gl_pos = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(gl_pos, DEC_BUILTIN, BI_POSITION)

    fn_id = b.new_id()
    b.entry_point(
        EM_VERTEX,
        fn_id,
        "main",
        [block, in_pos, in_uv, in_normal, out_uv, out_normal, gl_pos],
    )

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    pos = b.new_id()
    emit_load(w, vec3_t, pos, in_pos)
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    normal = b.new_id()
    emit_load(w, vec3_t, normal, in_normal)
    px = b.new_id()
    emit_extract(w, float_t, px, pos, 0)
    py = b.new_id()
    emit_extract(w, float_t, py, pos, 1)
    pz = b.new_id()
    emit_extract(w, float_t, pz, pos, 2)
    pos4 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, pos4, px, py, pz, c_one_f)

    mvp_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_mat4, mvp_ptr, block, c_zero_u)
    mvp = b.new_id()
    emit_load(w, mat4_t, mvp, mvp_ptr)
    clip = b.new_id()
    w += inst(OP_MATRIX_TIMES_VECTOR, vec4_t, clip, mvp, pos4)
    w += inst(OP_STORE, gl_pos, clip)

    nx = b.new_id()
    emit_extract(w, float_t, nx, normal, 0)
    ny = b.new_id()
    emit_extract(w, float_t, ny, normal, 1)
    nz = b.new_id()
    emit_extract(w, float_t, nz, normal, 2)
    normal4 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, normal4, nx, ny, nz, c_zero_f)
    model_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_mat4, model_ptr, block, c_one_u)
    model = b.new_id()
    emit_load(w, mat4_t, model, model_ptr)
    world4 = b.new_id()
    w += inst(OP_MATRIX_TIMES_VECTOR, vec4_t, world4, model, normal4)
    wx = b.new_id()
    emit_extract(w, float_t, wx, world4, 0)
    wy = b.new_id()
    emit_extract(w, float_t, wy, world4, 1)
    wz = b.new_id()
    emit_extract(w, float_t, wz, world4, 2)
    world3 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec3_t, world3, wx, wy, wz)
    w += inst(OP_STORE, out_normal, world3)
    w += inst(OP_STORE, out_uv, uv)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_mesh_fragment():
    """Fragment shader for the rotating textured cube example.

    Samples a combined image sampler (set 0, binding 0) at input location 0
    and shades it with a constant-direction light against the world-space
    normal at input location 1: `albedo.rgb * (0.25 + 0.75 * max(dot(n, l), 0))`.
    """
    light = (0.3714, 0.7428, 0.5571)
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    image_t = b.add_type(OP_TYPE_IMAGE, float_t, 1, 0, 0, 0, 1, 1)
    sampled_t = b.add_type(OP_TYPE_SAMPLED_IMAGE, image_t)
    ptr_uc_sampled = b.add_type(OP_TYPE_POINTER, SC_UNIFORM_CONSTANT, sampled_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero = b.add_const(float_t, f32(0.0))
    c_one = b.add_const(float_t, f32(1.0))
    c_ambient = b.add_const(float_t, f32(0.25))
    c_diffuse = b.add_const(float_t, f32(0.75))
    lx = b.add_const(float_t, f32(light[0]))
    ly = b.add_const(float_t, f32(light[1]))
    lz = b.add_const(float_t, f32(light[2]))
    light_dir = b.add_const_composite(vec3_t, lx, ly, lz)

    tex = b.add_variable(ptr_uc_sampled, SC_UNIFORM_CONSTANT)
    b.decorate(tex, DEC_DESCRIPTOR_SET, 0)
    b.decorate(tex, DEC_BINDING, 0)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 0)
    in_normal = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_normal, DEC_LOCATION, 1)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    glsl = b.import_ext_inst("GLSL.std.450")

    fn_id = b.new_id()
    b.entry_point(
        EM_FRAGMENT, fn_id, "main", [tex, in_uv, in_normal, out_color]
    )
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    combined = b.new_id()
    emit_load(w, sampled_t, combined, tex)
    albedo = b.new_id()
    w += inst(OP_IMAGE_SAMPLE_IMPLICIT_LOD, vec4_t, albedo, combined, uv)
    normal = b.new_id()
    emit_load(w, vec3_t, normal, in_normal)
    ndl = b.new_id()
    w += inst(OP_DOT, float_t, ndl, normal, light_dir)
    lit = b.new_id()
    w += inst(OP_EXT_INST, float_t, lit, glsl, GLSL_FMAX, ndl, c_zero)
    scaled = b.new_id()
    w += inst(OP_FMUL, float_t, scaled, lit, c_diffuse)
    bright = b.new_id()
    w += inst(OP_FADD, float_t, bright, scaled, c_ambient)
    cr = b.new_id()
    emit_extract(w, float_t, cr, albedo, 0)
    cg = b.new_id()
    emit_extract(w, float_t, cg, albedo, 1)
    cb = b.new_id()
    emit_extract(w, float_t, cb, albedo, 2)
    rgb = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec3_t, rgb, cr, cg, cb)
    shaded = b.new_id()
    w += inst(OP_VECTOR_TIMES_SCALAR, vec3_t, shaded, rgb, bright)
    sr = b.new_id()
    emit_extract(w, float_t, sr, shaded, 0)
    sg = b.new_id()
    emit_extract(w, float_t, sg, shaded, 1)
    sb = b.new_id()
    emit_extract(w, float_t, sb, shaded, 2)
    color = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, color, sr, sg, sb, c_one)
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_material_fragment():
    """Fragment shader for the Material uniform layout.

    Set 0 binding 0 is a combined image sampler (albedo), set 0 binding 1 is a
    uniform block holding two vec4s: `base_color` at byte offset 0 and
    `extras` (roughness, metallic, emissive, 1.0 packed as x, y, z, w) at byte
    offset 16. Inputs are location 0 uv and location 1 normal.

    Lighting uses the constant direction (0, 0, 1):
    base = albedo.rgb * base_color.rgb
    shaded = base * (0.25 + 0.75 * max(dot(n, l), 0))
    rgb = shaded + base * extras.z
    alpha = albedo.a * base_color.a
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    image_t = b.add_type(OP_TYPE_IMAGE, float_t, 1, 0, 0, 0, 1, 1)
    sampled_t = b.add_type(OP_TYPE_SAMPLED_IMAGE, image_t)
    ptr_uc_sampled = b.add_type(OP_TYPE_POINTER, SC_UNIFORM_CONSTANT, sampled_t)
    block_t = b.add_type(OP_TYPE_STRUCT, vec4_t, vec4_t)
    ptr_ub_block = b.add_type(OP_TYPE_POINTER, SC_UNIFORM, block_t)
    ptr_ub_vec4 = b.add_type(OP_TYPE_POINTER, SC_UNIFORM, vec4_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)
    c_one_u = b.add_const(uint_t, 1)
    c_zero = b.add_const(float_t, f32(0.0))
    c_ambient = b.add_const(float_t, f32(0.25))
    c_diffuse = b.add_const(float_t, f32(0.75))
    c_lz = b.add_const(float_t, f32(1.0))
    light_dir = b.add_const_composite(vec3_t, c_zero, c_zero, c_lz)

    tex = b.add_variable(ptr_uc_sampled, SC_UNIFORM_CONSTANT)
    b.decorate(tex, DEC_DESCRIPTOR_SET, 0)
    b.decorate(tex, DEC_BINDING, 0)
    params = b.add_variable(ptr_ub_block, SC_UNIFORM)
    b.decorate(params, DEC_DESCRIPTOR_SET, 0)
    b.decorate(params, DEC_BINDING, 1)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    b.member_decorate(block_t, 1, DEC_OFFSET, 16)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 0)
    in_normal = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_normal, DEC_LOCATION, 1)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    glsl = b.import_ext_inst("GLSL.std.450")

    fn_id = b.new_id()
    b.entry_point(
        EM_FRAGMENT, fn_id, "main",
        [tex, params, in_uv, in_normal, out_color],
    )
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())

    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    combined = b.new_id()
    emit_load(w, sampled_t, combined, tex)
    albedo = b.new_id()
    w += inst(OP_IMAGE_SAMPLE_IMPLICIT_LOD, vec4_t, albedo, combined, uv)

    normal = b.new_id()
    emit_load(w, vec3_t, normal, in_normal)
    ndl = b.new_id()
    w += inst(OP_DOT, float_t, ndl, normal, light_dir)
    lit = b.new_id()
    w += inst(OP_EXT_INST, float_t, lit, glsl, GLSL_FMAX, ndl, c_zero)
    scaled = b.new_id()
    w += inst(OP_FMUL, float_t, scaled, lit, c_diffuse)
    shade = b.new_id()
    w += inst(OP_FADD, float_t, shade, scaled, c_ambient)

    ar = b.new_id()
    emit_extract(w, float_t, ar, albedo, 0)
    ag = b.new_id()
    emit_extract(w, float_t, ag, albedo, 1)
    ab = b.new_id()
    emit_extract(w, float_t, ab, albedo, 2)
    aa = b.new_id()
    emit_extract(w, float_t, aa, albedo, 3)
    albedo_rgb = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec3_t, albedo_rgb, ar, ag, ab)

    base_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_ub_vec4, base_ptr, params, c_zero_u)
    base_color = b.new_id()
    emit_load(w, vec4_t, base_color, base_ptr)
    br = b.new_id()
    emit_extract(w, float_t, br, base_color, 0)
    bg = b.new_id()
    emit_extract(w, float_t, bg, base_color, 1)
    bb = b.new_id()
    emit_extract(w, float_t, bb, base_color, 2)
    ba = b.new_id()
    emit_extract(w, float_t, ba, base_color, 3)
    base_rgb = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec3_t, base_rgb, br, bg, bb)

    base = b.new_id()
    w += inst(OP_FMUL, vec3_t, base, albedo_rgb, base_rgb)
    shaded = b.new_id()
    w += inst(OP_VECTOR_TIMES_SCALAR, vec3_t, shaded, base, shade)

    extras_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_ub_vec4, extras_ptr, params, c_one_u)
    extras = b.new_id()
    emit_load(w, vec4_t, extras, extras_ptr)
    emissive = b.new_id()
    emit_extract(w, float_t, emissive, extras, 2)
    em = b.new_id()
    w += inst(OP_VECTOR_TIMES_SCALAR, vec3_t, em, base, emissive)
    rgb = b.new_id()
    w += inst(OP_FADD, vec3_t, rgb, shaded, em)

    cr = b.new_id()
    emit_extract(w, float_t, cr, rgb, 0)
    cg = b.new_id()
    emit_extract(w, float_t, cg, rgb, 1)
    cb = b.new_id()
    emit_extract(w, float_t, cb, rgb, 2)
    alpha = b.new_id()
    w += inst(OP_FMUL, float_t, alpha, aa, ba)
    color = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, color, cr, cg, cb, alpha)
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_sprite_vertex():
    """Vertex shader for 2D sprites.

    Inputs: location 0 vec3 position, location 1 vec2 uv. Push constants: a
    column-major `mat4 transform` at offset 0 and `vec4 tint` at offset 64.
    Outputs: location 0 vec2 uv and the built-in clip position
    `transform * vec4(pos, 1)` (the transform maps positions straight into
    clip space, so no projection is applied).
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec3_t = b.add_type(OP_TYPE_VECTOR, float_t, 3)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    mat4_t = b.add_type(OP_TYPE_MATRIX, vec4_t, 4)
    block_t = b.add_type(OP_TYPE_STRUCT, mat4_t, vec4_t)
    ptr_pc_block = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, block_t)
    ptr_pc_mat4 = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, mat4_t)
    ptr_in_vec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec3_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_out_vec2 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)
    c_one_f = b.add_const(float_t, f32(1.0))

    block = b.add_variable(ptr_pc_block, SC_PUSH_CONSTANT)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_COL_MAJOR)
    b.member_decorate(block_t, 0, DEC_MATRIX_STRIDE, 16)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    b.member_decorate(block_t, 1, DEC_OFFSET, 64)

    in_pos = b.add_variable(ptr_in_vec3, SC_INPUT)
    b.decorate(in_pos, DEC_LOCATION, 0)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 1)
    out_uv = b.add_variable(ptr_out_vec2, SC_OUTPUT)
    b.decorate(out_uv, DEC_LOCATION, 0)
    gl_pos = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(gl_pos, DEC_BUILTIN, BI_POSITION)

    fn_id = b.new_id()
    b.entry_point(
        EM_VERTEX, fn_id, "main",
        [block, in_pos, in_uv, out_uv, gl_pos],
    )

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    pos = b.new_id()
    emit_load(w, vec3_t, pos, in_pos)
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    px = b.new_id()
    emit_extract(w, float_t, px, pos, 0)
    py = b.new_id()
    emit_extract(w, float_t, py, pos, 1)
    pz = b.new_id()
    emit_extract(w, float_t, pz, pos, 2)
    pos4 = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, pos4, px, py, pz, c_one_f)
    xform_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_mat4, xform_ptr, block, c_zero_u)
    xform = b.new_id()
    emit_load(w, mat4_t, xform, xform_ptr)
    clip = b.new_id()
    w += inst(OP_MATRIX_TIMES_VECTOR, vec4_t, clip, xform, pos4)
    w += inst(OP_STORE, gl_pos, clip)
    w += inst(OP_STORE, out_uv, uv)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_sprite_fragment():
    """Fragment shader for 2D sprites.

    Samples a combined image sampler (set 0, binding 0) at input location 0 uv
    and multiplies it componentwise by the push-constant `vec4 tint` at byte
    offset 64 (push constant block: mat4 transform at 0, vec4 tint at 64).
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec2_t = b.add_type(OP_TYPE_VECTOR, float_t, 2)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    mat4_t = b.add_type(OP_TYPE_MATRIX, vec4_t, 4)
    image_t = b.add_type(OP_TYPE_IMAGE, float_t, 1, 0, 0, 0, 1, 1)
    sampled_t = b.add_type(OP_TYPE_SAMPLED_IMAGE, image_t)
    ptr_uc_sampled = b.add_type(OP_TYPE_POINTER, SC_UNIFORM_CONSTANT, sampled_t)
    block_t = b.add_type(OP_TYPE_STRUCT, mat4_t, vec4_t)
    ptr_pc_block = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, block_t)
    ptr_pc_vec4 = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, vec4_t)
    ptr_in_vec2 = b.add_type(OP_TYPE_POINTER, SC_INPUT, vec2_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_one_u = b.add_const(uint_t, 1)

    tex = b.add_variable(ptr_uc_sampled, SC_UNIFORM_CONSTANT)
    b.decorate(tex, DEC_DESCRIPTOR_SET, 0)
    b.decorate(tex, DEC_BINDING, 0)
    block = b.add_variable(ptr_pc_block, SC_PUSH_CONSTANT)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_COL_MAJOR)
    b.member_decorate(block_t, 0, DEC_MATRIX_STRIDE, 16)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    b.member_decorate(block_t, 1, DEC_OFFSET, 64)
    in_uv = b.add_variable(ptr_in_vec2, SC_INPUT)
    b.decorate(in_uv, DEC_LOCATION, 0)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(
        EM_FRAGMENT, fn_id, "main", [tex, block, in_uv, out_color]
    )
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    uv = b.new_id()
    emit_load(w, vec2_t, uv, in_uv)
    combined = b.new_id()
    emit_load(w, sampled_t, combined, tex)
    albedo = b.new_id()
    w += inst(OP_IMAGE_SAMPLE_IMPLICIT_LOD, vec4_t, albedo, combined, uv)
    tint_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_vec4, tint_ptr, block, c_one_u)
    tint = b.new_id()
    emit_load(w, vec4_t, tint, tint_ptr)
    color = b.new_id()
    w += inst(OP_FMUL, vec4_t, color, albedo, tint)
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_compute_fill():
    """Compute shader writing index + addend into a storage buffer.

    Set 0 binding 0 is a storage buffer holding one runtime array of float
    (array stride 4, Block layout). The push constant block holds one float
    `addend` at byte offset 0. With local size (4, 1, 1), each invocation
    writes `float(gl_GlobalInvocationID.x) + addend` to the element at the
    same index.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    uvec3_t = b.add_type(OP_TYPE_VECTOR, uint_t, 3)
    runtime_array_t = b.add_type(OP_TYPE_RUNTIME_ARRAY, float_t)
    block_t = b.add_type(OP_TYPE_STRUCT, runtime_array_t)
    ptr_sb_block = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, block_t)
    ptr_sb_float = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, float_t)
    push_t = b.add_type(OP_TYPE_STRUCT, float_t)
    ptr_pc_push = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, push_t)
    ptr_pc_float = b.add_type(OP_TYPE_POINTER, SC_PUSH_CONSTANT, float_t)
    ptr_in_uvec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, uvec3_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)

    b.decorate(runtime_array_t, DEC_ARRAY_STRIDE, 4)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)
    b.decorate(push_t, DEC_BLOCK)
    b.member_decorate(push_t, 0, DEC_OFFSET, 0)

    out_buffer = b.add_variable(ptr_sb_block, SC_STORAGE_BUFFER)
    b.decorate(out_buffer, DEC_DESCRIPTOR_SET, 0)
    b.decorate(out_buffer, DEC_BINDING, 0)
    addend_block = b.add_variable(ptr_pc_push, SC_PUSH_CONSTANT)
    gl_gid = b.add_variable(ptr_in_uvec3, SC_INPUT)
    b.decorate(gl_gid, DEC_BUILTIN, BI_GLOBAL_INVOCATION_ID)

    fn_id = b.new_id()
    b.entry_point(
        EM_COMPUTE, fn_id, "main", [out_buffer, addend_block, gl_gid],
    )
    b.execution_mode(fn_id, EXEC_LOCAL_SIZE, 4, 1, 1)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    gid = b.new_id()
    emit_load(w, uvec3_t, gid, gl_gid)
    index = b.new_id()
    emit_extract(w, uint_t, index, gid, 0)
    index_f = b.new_id()
    w += inst(OP_CONVERT_U_TO_F, float_t, index_f, index)
    addend_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_pc_float, addend_ptr, addend_block, c_zero_u)
    addend = b.new_id()
    emit_load(w, float_t, addend, addend_ptr)
    value = b.new_id()
    w += inst(OP_FADD, float_t, value, index_f, addend)
    elem_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_sb_float, elem_ptr, out_buffer, c_zero_u, index)
    w += inst(OP_STORE, elem_ptr, value)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_compute_double():
    """Compute shader doubling every element of a storage buffer in place.

    Set 0 binding 0 is a storage buffer holding one runtime array of float
    (array stride 4, Block layout). With local size (4, 1, 1), each invocation
    loads the element at gl_GlobalInvocationID.x, multiplies it by 2.0, and
    stores it back to the same index.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    uvec3_t = b.add_type(OP_TYPE_VECTOR, uint_t, 3)
    runtime_array_t = b.add_type(OP_TYPE_RUNTIME_ARRAY, float_t)
    block_t = b.add_type(OP_TYPE_STRUCT, runtime_array_t)
    ptr_sb_block = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, block_t)
    ptr_sb_float = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, float_t)
    ptr_in_uvec3 = b.add_type(OP_TYPE_POINTER, SC_INPUT, uvec3_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)
    c_two_f = b.add_const(float_t, f32(2.0))

    b.decorate(runtime_array_t, DEC_ARRAY_STRIDE, 4)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)

    buffer_var = b.add_variable(ptr_sb_block, SC_STORAGE_BUFFER)
    b.decorate(buffer_var, DEC_DESCRIPTOR_SET, 0)
    b.decorate(buffer_var, DEC_BINDING, 0)
    gl_gid = b.add_variable(ptr_in_uvec3, SC_INPUT)
    b.decorate(gl_gid, DEC_BUILTIN, BI_GLOBAL_INVOCATION_ID)

    fn_id = b.new_id()
    b.entry_point(EM_COMPUTE, fn_id, "main", [buffer_var, gl_gid])
    b.execution_mode(fn_id, EXEC_LOCAL_SIZE, 4, 1, 1)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    gid = b.new_id()
    emit_load(w, uvec3_t, gid, gl_gid)
    index = b.new_id()
    emit_extract(w, uint_t, index, gid, 0)
    elem_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_sb_float, elem_ptr, buffer_var, c_zero_u, index)
    value = b.new_id()
    emit_load(w, float_t, value, elem_ptr)
    doubled = b.new_id()
    w += inst(OP_FMUL, float_t, doubled, value, c_two_f)
    w += inst(OP_STORE, elem_ptr, doubled)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def build_storage_fragment():
    """Fragment shader reading element 0 of a storage buffer.

    Set 0 binding 0 is a read-only storage buffer holding one runtime array of
    float (array stride 4, Block layout). The shader outputs
    `vec4(value, 0.0, 0.0, 1.0)` at output location 0, where value is the
    float at element 0.
    """
    b = Builder()
    void_t = b.add_type(OP_TYPE_VOID)
    uint_t = b.add_type(OP_TYPE_INT, 32, 0)
    float_t = b.add_type(OP_TYPE_FLOAT, 32)
    vec4_t = b.add_type(OP_TYPE_VECTOR, float_t, 4)
    runtime_array_t = b.add_type(OP_TYPE_RUNTIME_ARRAY, float_t)
    block_t = b.add_type(OP_TYPE_STRUCT, runtime_array_t)
    ptr_sb_block = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, block_t)
    ptr_sb_float = b.add_type(OP_TYPE_POINTER, SC_STORAGE_BUFFER, float_t)
    ptr_out_vec4 = b.add_type(OP_TYPE_POINTER, SC_OUTPUT, vec4_t)
    fn_t = b.add_type(OP_TYPE_FUNCTION, void_t)

    c_zero_u = b.add_const(uint_t, 0)
    c_zero_f = b.add_const(float_t, f32(0.0))
    c_one_f = b.add_const(float_t, f32(1.0))

    b.decorate(runtime_array_t, DEC_ARRAY_STRIDE, 4)
    b.decorate(block_t, DEC_BLOCK)
    b.member_decorate(block_t, 0, DEC_OFFSET, 0)

    buffer_var = b.add_variable(ptr_sb_block, SC_STORAGE_BUFFER)
    b.decorate(buffer_var, DEC_DESCRIPTOR_SET, 0)
    b.decorate(buffer_var, DEC_BINDING, 0)
    b.decorate(buffer_var, DEC_NON_WRITABLE)
    out_color = b.add_variable(ptr_out_vec4, SC_OUTPUT)
    b.decorate(out_color, DEC_LOCATION, 0)

    fn_id = b.new_id()
    b.entry_point(EM_FRAGMENT, fn_id, "main", [buffer_var, out_color])
    b.execution_mode(fn_id, EXEC_ORIGIN_UPPER_LEFT)

    w = []
    w += inst(OP_FUNCTION, void_t, fn_id, 0, fn_t)
    w += inst(OP_LABEL, b.new_id())
    elem_ptr = b.new_id()
    w += inst(OP_ACCESS_CHAIN, ptr_sb_float, elem_ptr, buffer_var, c_zero_u, c_zero_u)
    value = b.new_id()
    emit_load(w, float_t, value, elem_ptr)
    color = b.new_id()
    w += inst(OP_COMPOSITE_CONSTRUCT, vec4_t, color, value, c_zero_f, c_zero_f, c_one_f)
    w += inst(OP_STORE, out_color, color)
    w += inst(OP_RETURN)
    w += inst(OP_FUNCTION_END)
    return b.finish(w)


def to_bytes(words):
    return b"".join(struct.pack("<I", w & 0xFFFFFFFF) for w in words)


def main():
    root = Path(__file__).resolve().parent.parent
    test_out = root / "tests" / "shaders"
    example_out = root / "examples" / "rotating_cube" / "shaders"
    test_out.mkdir(parents=True, exist_ok=True)
    example_out.mkdir(parents=True, exist_ok=True)
    modules = {
        "fullscreen.vert.spv": build_fullscreen_vertex(False),
        "fullscreen_uv.vert.spv": build_fullscreen_vertex(True),
        "solid.frag.spv": build_solid_fragment(True, False, False, True),
        "color.vert.spv": build_color_vertex(),
        "color.frag.spv": build_color_fragment(),
        "uniform.frag.spv": build_block_fragment(SC_UNIFORM, 0, 0),
        "push.frag.spv": build_block_fragment(SC_PUSH_CONSTANT, 0, 0),
        "texture.frag.spv": build_texture_fragment(),
        "material.frag.spv": build_material_fragment(),
        "sprite.vert.spv": build_sprite_vertex(),
        "sprite.frag.spv": build_sprite_fragment(),
        "compute_fill.spv": build_compute_fill(),
        "compute_double.spv": build_compute_double(),
        "storage.frag.spv": build_storage_fragment(),
        "explicit_lod.frag.spv": build_explicit_lod_fragment(),
        "unsupported_stage.spv": build_fullscreen_vertex(False, 3),
    }
    for name, words in modules.items():
        (test_out / name).write_bytes(to_bytes(words))
        print(f"wrote tests/shaders/{name}: {len(words)} words")
    examples = {
        "mesh.vert.spv": build_mesh_vertex(),
        "mesh.frag.spv": build_mesh_fragment(),
    }
    for name, words in examples.items():
        (test_out / name).write_bytes(to_bytes(words))
        (example_out / name).write_bytes(to_bytes(words))
        print(f"wrote tests/shaders/{name}: {len(words)} words")
        print(f"wrote examples/rotating_cube/shaders/{name}: {len(words)} words")


if __name__ == "__main__":
    main()
