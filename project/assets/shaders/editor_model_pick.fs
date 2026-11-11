[OPENGL VERSION]

#ifdef GL_ES
    precision mediump float;
    precision mediump int;
#endif

// Selection IDs are data, independent of imported material colors and alpha.
uniform vec4 entityIdColor;

out vec4 color;

void main()
{
    color = entityIdColor;
}
