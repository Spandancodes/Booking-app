# import csv

# with open("syllabus.csv", "r") as file:
#     reader = csv.reader(file)


# name= "Jose Mourinho"

# a= len(name)
# for i in range(a):
#     print(name[i])


# main = "ABCD EF"

# s1 = main.strip()[1:]                  
# s2 = main.replace("ABC", "abc")  

# print(s1)
# print(s2)

# s = "   ABC   "
# print(s.strip())    

# s = "Python is fun"
# print(s.replace("fun", "awesome"))

# s = input("Enter your fav player: ")

# player = s.split()
# result = ""

# for i in range(len(player)):
#     if i % 2 == 1:
#         result += player[i][::-1] + " "
#     else:
#         result += player[i] + " "

# print(result.strip())


# class Main {

#     public static void execute() {
#         ArrayList<String> teachers = new ArrayList<>(Arrays.asList
#         (
#             "cricketer: Rahul Sharma",
#             "air force: Amit Verma",
#             "actor: Priya Singh",
#             "doctor: Sneha Gupta",
#             "archery: Arjun Das",
#             "fashion: Aditi Rao Hydari"
#         )); 
       
#     }
#     String GOAT = "Cristiano";
#     private static void sidechickfunction(String[] args) {
        
#         if (teachers.size() == Cricketer) {
#             System.out.println("Cricketer: Rahul Sharma");
#         } 
#     }

#     private static void sidechick2(String[] args) {
#             if teachers.size()= Cricketer {
#                 System.out.println("Fashion: Aditi Rao Hydari");
#             } 
#         }

#     public static void main(String[] args) {
#         execute();
#         sidechickfunction(args);
#         sidechick2(args);
#     }
# }

# class Service {
#     static int cost(int n) {
#         return n * 10;
#     }

#     int cost(double n) {
#         return (int)(n * 10);
#     }

#     public static void main(String[] args) {
#         System.out.println(Service.cost(5));

#         Service obj = new Service();
#         System.out.println(obj.cost(5.5));
#     }
# }

# 5
# 50

# 5.5
# 55

# import numpy as np
# import pandas as pd


# s1 = pd.Series([1, 2, 3, 4, 5], index=['a', 'b', 'c', 'd', 'e'])

# # print(s1[1:3])
# print(s1['b':'d'])


# const word = "hello";
# const text= "Hello, world! This is a test string.";

# const regex = new RegExp(word, "i");


# import React, { useState } from 'react';

# function App() {
#     const [click, setClick] = useState(0);
#     return (
#         <div>
#             <p>You clicked {click} times</p>
#             <button onClick={() => setClick(click + 1)}>
#                 Click me
#             </button>
#         </div>
#     );
# }

# export default App;



# import React,
# {
#     useReducer
# } from "react";

# // Defining the initial state and the reducer
# const initialState = 0;
# const reducer = (state, action) => {
#     switch (action) {
#         case "add":
#             return state + 1;
#         case "subtract":
#             return state - 1;
#         case "reset":
#             return 0;
#         default:
#             throw new Error("Unexpected action");
#     }
# };

# const App = () => {
#     // Initialising useReducer hook
#     const [count, dispatch] =
#         useReducer(reducer, initialState);
#     return (
#         <div>
#             <h2>{count}</h2>
#             <button onClick={() => dispatch("add")}>
#                 add
#             </button>
#             <button onClick={() => dispatch("subtract")}>
#                 subtract
#             </button>
#             <button onClick={() => dispatch("reset")}>
#                 reset
#             </button>
#         </div>
#     );
# };

# export default App;