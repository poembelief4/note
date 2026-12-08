package swings3.task2;

import java.awt.*;

public interface Colorable {
    void setColorPalettes(Color[] colors);
    void useColorPalette(int paletteIndex);
    Color getColor();
}
