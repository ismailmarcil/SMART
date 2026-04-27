import React, { useState } from 'react';
import { View, Button, Text, StyleSheet } from 'react-native';

export default function App() {
  const [count, setCount] = useState(0);

  return (
    <View style={styles.container}>
      <Text style={styles.text}>
        You clicked {count} times
      </Text>
      <Text style={styles.text}>
        STOP CLICKING OMAR !
      </Text>

      <Button
        title="Click me"
        onPress={() => setCount(count + 1)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: 'white',
  },

  text: {
    fontSize: 20,
    marginBottom: 20,
    color: 'black',
  },
});
