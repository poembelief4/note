package swings2.practice;


import java.awt.*;

public class Rectangle extends Shape {

    private int width;
    private int height;
    private int now_x;
    private int now_width;
    private int now_height;

    public Rectangle(int width, int height) {
        this.height = now_height=height;
        this.width = now_width=width;
        now_x=x;
        if(width != height){
            this.color = Color.GREEN;
        }
//        System.out.println(now_x);
    }

    @Override
    public int getSize(){
        return width;
    }

    @Override
    public void draw(Graphics2D g2d) {
        g2d.setColor(color);
        g2d.fillRect(now_x, y, now_width, now_height);
    }

    @Override
    public String getShapeName() {
        return "Rectangle";
    }


    public int getWidth() {
        return width;
    }

    public int getHeight() {
        return height;
    }

    @Override
    public void shift(){
        if (width==height){
            now_height*=1.5;
            now_width*=1.5;
        }
        else{
            now_x-=20;
            System.out.println(now_x);
        }
    }

    @Override
    public void reset(){
        if(width==height){
            now_width=width;
            now_height=height;
        }
        else{
            now_x=x;
        }
    }

    @Override
    public void setPosition(int x, int y) {
        this.x = x;
        this.y = y;
        if(now_x==0) now_x=x;
    }

}