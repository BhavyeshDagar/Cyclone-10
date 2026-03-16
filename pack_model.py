import zipfile

print("Packing files safely...")
try:
    # This creates a brand new, perfect ZIP file
    with zipfile.ZipFile('perfect_model_package.zip', 'w') as archive:
        # We tell it to grab the original, unbroken files
        archive.write('cyclone_lstm_multioutput.pth')
        archive.write('scaler_X.pkl')
        archive.write('scaler_y.pkl')
    print("✅ Success! 'perfect_model_package.zip' has been created.")
except Exception as e:
    print(f"❌ Error: {e} (Make sure your original .pth file is in this folder!)")