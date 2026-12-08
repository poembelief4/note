package swings3.task1;

import javax.swing.*;
import java.awt.*;
import java.util.ArrayList;
import java.util.Collections;

public class DrawingPanel extends JPanel {
    private ArrayList<Circle> circles = new ArrayList<>();



    public DrawingPanel() {
        setLayout(new BorderLayout());

        generateCircles();

        JPanel circlePanel = new JPanel(){
            @Override
            protected void paintComponent(Graphics g) {
                super.paintComponent(g);
                for (Circle c : circles) {
                    c.draw((Graphics2D) g);
                }
            }
        };
        circlePanel.setPreferredSize(new Dimension(600, 400));
        add(circlePanel, BorderLayout.CENTER);


        JPanel buttons = new JPanel(new FlowLayout());
        JButton brushButton = new JButton("brush");
        JButton sortButton = new JButton("sort");

        sortButton.setEnabled(false);

        brushButton.addActionListener(e -> {
            // TODO
            // apply colors to the circle list iteratively

            sortButton.setEnabled(true);
            brushButton.setEnabled(false);
        });

        sortButton.addActionListener(e -> {
            // TODO
            // sort circles;
            // iterate the sorted list and reposition each circle to be centered
        });

        buttons.add(brushButton);
        buttons.add(sortButton);

        add(buttons, BorderLayout.SOUTH);


    }

    private void generateCircles() {

        circles.add(new Circle(100, 100, 70));
        circles.add(new Circle(300, 120, 80));
        circles.add(new Circle(450, 100, 40));
        circles.add(new Circle(150, 300, 50));
        circles.add(new Circle(400, 300, 60));
        circles.add(new Circle(100, 200, 20));
        circles.add(new Circle(500, 350, 30));
        circles.add(new Circle(50, 50, 10));

        // TODO set the color palette for each circle to be RAINBOW
    }




}
