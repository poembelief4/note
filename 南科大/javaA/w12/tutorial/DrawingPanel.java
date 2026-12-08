package swings2.tutorial;

import javax.swing.*;
import java.awt.*;


public class DrawingPanel extends JPanel {

    public DrawingPanel() {
        setPreferredSize(new Dimension(400, 400));
        setLayout(new GridLayout(2, 2, 20, 20));  // 2x2 grid with 20px gaps

        // Polymorphism array
        Shape[] shapes = new Shape[]{
                new Rectangle(50,50), // square
                new Triangle(),
                new Rectangle(80,30),
                new Circle()
        };

        JButton[] buttons = new JButton[4];


        // Create buttons with shapes
        for (int i = 0; i < shapes.length; i++) {
            Shape shape = shapes[i];

            buttons[i] = new JButton() {
                @Override
                protected void paintComponent(Graphics g) {
                    super.paintComponent(g);
                    Graphics2D g2d = (Graphics2D) g;

                    boolean isSquare = false;
                    if(shape instanceof Rectangle){
                        Rectangle rect = (Rectangle) shape;
                        isSquare = rect.getWidth() == rect.getHeight();
                    }

                    // Center shape in button
                    if(shape instanceof Rectangle && !isSquare){
                        shape.setPosition((getWidth() - ((Rectangle) shape).getWidth())/2,
                                (getHeight() - ((Rectangle) shape).getHeight())/2);
                    }
                    else{ // Polymorphism call on getSize()
                        shape.setPosition(
                                (getWidth() - shape.getSize()) / 2,
                                (getHeight() - shape.getSize()) / 2
                        );
                    }

                    shape.draw(g2d);
                }
            };

            // Add click event. Polymorphism call on getShapeName()
            buttons[i].addActionListener(e -> JOptionPane.showMessageDialog(
                    this,
                    "This is a " + shape.getShapeName(),
                    "Shape Information",
                    JOptionPane.INFORMATION_MESSAGE
            ));

            // Add button to panel
            add(buttons[i]);
        }
    }
}