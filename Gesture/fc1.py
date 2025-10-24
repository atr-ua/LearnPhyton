import os
import cv2
import face_recognition
import tkinter as tk
from tkinter import filedialog

def load_known_faces(known_faces_dir):
    known_face_encodings = []
    known_face_names = []

    for filename in os.listdir(known_faces_dir):
        if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            image_path = os.path.join(known_faces_dir, filename)
            try:
                image = face_recognition.load_image_file(image_path)
                encoding = face_recognition.face_encodings(image)[0]
                known_face_encodings.append(encoding)
                known_face_names.append(filename.split('.')[0])  # Assuming the filename is the name of the person
            except:
                print(f"Error processing {image_path}")
    return known_face_encodings, known_face_names

def process_images_in_directory(directory, known_faces_dir):
    known_face_encodings, known_face_names = load_known_faces(known_faces_dir)
    result_file_path = os.path.join(directory, 'face_detection_results.csv')

    with open(result_file_path, 'w') as result_file:
        # Write CSV header
        result_file.write("Person ID,File Path\n")
        
        for root, _, files in os.walk(directory):
            for filename in files:
                if filename.lower().endswith(('.png', '.jpg', '.jpeg')):
                    image_path = os.path.join(root, filename)
                    try:
                        image = face_recognition.load_image_file(image_path)
                        
                        # Find all face locations and encodings in the current image
                        face_locations = face_recognition.face_locations(image)
                        face_encodings = face_recognition.face_encodings(image, face_locations)

                        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                            matches = face_recognition.compare_faces(known_face_encodings, face_encoding)
                            
                            name = "Unknown"
                            if True in matches:
                                first_match_index = matches.index(True)
                                name = known_face_names[first_match_index]
                            
                            result_file.write(f"{name},{image_path}\n")
                    except Exception as e:
                        print(f"Error processing {image_path}: {e}")

def select_directory_and_process():
    root = tk.Tk()
    root.withdraw()  # Hide the main window

    directory_to_scan = filedialog.askdirectory(title="Select Directory to Scan")
    if not directory_to_scan:
        print("No directory selected.")
        return

    known_faces_directory = filedialog.askdirectory(title="Select Directory with Known Faces")
    if not known_faces_directory:
        print("No known faces directory selected.")
        return

    process_images_in_directory(directory_to_scan, known_faces_directory)

# Run the GUI
select_directory_and_process()
