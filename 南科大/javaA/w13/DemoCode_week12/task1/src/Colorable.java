package swings3.task1;

import java.awt.Color;

public interface Colorable {
    void setColorPalettes(Color[] colors);
    void useColorPalette(int paletteIndex);
    Color getColor();
}
