"""Geometry Nodes from Python, as arithmetic: E.math("ADD", a, b) and its friends make a node and wire its inputs
(a socket, or a number or vector to set), and give back its output, so a formula reads almost as written."""
import bpy


class Expr:
    def __init__(self, ng):
        self.ng, self.nodes, self.links = ng, ng.nodes, ng.links

    def wire(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.links.new(v, sock)
        else:
            sock.default_value = v

    def node(self, kind, inputs=(), **props):
        n = self.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in inputs:
            self.wire(n.inputs[k], v)
        return n

    # numbers
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.wire(s, v)
        return n.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def div(self, a, b): return self.math("DIVIDE", a, b)
    def pow(self, a, b): return self.math("POWER", a, b)
    def max(self, a, b): return self.math("MAXIMUM", a, b)
    def min(self, a, b): return self.math("MINIMUM", a, b)
    def exp(self, a): return self.math("EXPONENT", a)
    def abs(self, a): return self.math("ABSOLUTE", a)
    def sin(self, a): return self.math("SINE", a)
    def fract(self, a): return self.math("FRACT", a)
    def lt(self, a, b): return self.math("LESS_THAN", a, b)        # 1 where a < b, else 0
    def gt(self, a, b): return self.math("GREATER_THAN", a, b)
    def clamp(self, a): return self.math("ADD", a, 0.0, clamp=True)

    def mix(self, a, b, f):
        """a to b as f goes 0 to 1 (numbers)."""
        return self.add(a, self.mul(self.sub(b, a), f))

    # vectors
    def vec(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.wire(n.inputs[0], a)
        self.wire(n.inputs[1], b)
        if scale is not None:
            self.wire(n.inputs[3], scale)
        return n.outputs[1] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs[0]

    def vadd(self, a, b): return self.vec("ADD", a, b)
    def vsub(self, a, b): return self.vec("SUBTRACT", a, b)
    def scale(self, a, s): return self.vec("SCALE", a, scale=s)

    def vmix(self, a, b, f):
        """a to b as f goes 0 to 1 (vectors, f a number)."""
        return self.vadd(a, self.scale(self.vsub(b, a), f))

    def xyz(self, x=0.0, y=0.0, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)):
            self.wire(s, v)
        return n.outputs[0]

    # geometry
    def attr(self, name, kind="FLOAT"):
        n = self.node("GeometryNodeInputNamedAttribute", data_type=kind)
        n.inputs["Name"].default_value = name
        return n.outputs[0]

    def store(self, geo, name, value, kind="FLOAT", selection=None):
        n = self.node("GeometryNodeStoreNamedAttribute", data_type=kind, domain="POINT")
        self.wire(n.inputs["Geometry"], geo)
        self.wire(n.inputs["Selection"], selection)
        n.inputs["Name"].default_value = name
        self.wire(n.inputs["Value"], value)
        return n.outputs[0]

    def where(self, a, b=.5, op="GREATER_THAN"):
        """A selection: where the number a is over b (or op)."""
        n = self.node("FunctionNodeCompare", data_type="FLOAT", operation=op)
        self.wire(n.inputs["A"], a)
        self.wire(n.inputs["B"], b)
        return n.outputs[0]
